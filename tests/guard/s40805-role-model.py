# section 40805
FAMILY = "role-model"
ROLE_MODEL_RULE = "agent-role-model"
ROLE_REMEDY = "drop the model field"
ROLE_DEFAULT_REMEDY = "name the role's model (sonnet)"
# A refusal for this rule names its remedy and no other target: not the table, not the agents folder.
ROLE_LACKS = ("docs/decisions", "agent-model-cap.md", "agents/")
# A refusal for a role with a row says to drop the model field, which the spawn hook fills. It names no model to set or
# spawn with. Only a spawn with no row and no record keeps the naming remedy (ROLE_DEFAULT_REMEDY).
ROLE_NAMING = ("Spawn it with model", "name the role's model", "set model ")
# A reviewer's refusal also names the `Round N of 3` marker and the rounds that allow it. Those rounds are read from
# the guard under test (ROLE_REVIEWER_FREE_ROUNDS), never copied here. A refusal for any other role names neither.
ROUND_MARKER = "Round N of 3"
FREE_ROUND_MARKERS = tuple("Round %s of 3" % n for n in _load_guard_module().ROLE_REVIEWER_FREE_ROUNDS)
# The sentence a reviewer's refusal says about the first round and the test-author, as a literal (never the guard's text).
ROUND_ONE_SENTENCE = "round 1 and the test-author run on their role's model"
# The sentence a reviewer's refusal says when the first round has a row above its row: the test-author alone, as a literal.
TEST_AUTHOR_SENTENCE = "the test-author runs on its role's model"
# The first-line form a fix verifier on a later round names: the round marker, then the words of the form `(fix check)`.
ROUND_FIX_FORM = "Round N of 3 (fix check)"
# The Explore audit marker (shiv, Nov 1 11:43 CST, page item 107, pick a). A literal, not the guard's EXPLORE_AUDIT_MARKER:
# that constant is new, and a read at import time would fail every case on the old code.
EXPLORE_MARKER = "Audit:"
UNSET_DEFAULT = {"CLAUDE_CODE_SUBAGENT_MODEL": None}
EMPTY_DEFAULT = {"CLAUDE_CODE_SUBAGENT_MODEL": ""}
SONNET_DEFAULT = {"CLAUDE_CODE_SUBAGENT_MODEL": "sonnet"}
# The Workflow default is the model a no-model Workflow agent() call is served (settings.json sets it to sonnet). The
# Agent default above is another variable, so each Workflow case strips it and the Workflow variable alone sets the model.
WORKFLOW_UNSET = {"CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL": None, "CLAUDE_CODE_SUBAGENT_MODEL": None}
WORKFLOW_SONNET = {"CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL": "sonnet", "CLAUDE_CODE_SUBAGENT_MODEL": None}
WORKFLOW_HAIKU = {"CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL": "haiku", "CLAUDE_CODE_SUBAGENT_MODEL": None}

ROLE_TABLE_HEAD = "# Agent model cap\n\n| Point | Model | Effort |\n|---|---|---|\n"
ROLE_TABLE_TEST_AUTHOR_HAIKU = ROLE_TABLE_HEAD + "| test-author | haiku | xhigh |\n"
ROLE_TABLE_TEST_AUTHOR_SONNET = ROLE_TABLE_HEAD + "| test-author | sonnet | high |\n"
# The qualifier rows (`reviewer, rounds 2 and 3`, `builder, try 3 after`, `... that audits`) name no role.
ROLE_TABLE_RULES = ROLE_TABLE_HEAD + (
    "| Explore | haiku | xhigh |\n"
    "| claude-code-guide | sonnet | low |\n"
    "| Explore that audits or judges meaning, not a plain search | sonnet, when its brief's first non-blank line "
    "carries the `Audit:` marker; or opus on the owner's grant (2026-10-21 ruling, class level); set per spawn, "
    "which overrides the frontmatter `haiku` | high |\n"
    "| test-author | sonnet | low |\n"
    "| reviewer | sonnet | medium |\n"
    "| reviewer, rounds 2 and 3 | sonnet, the ceiling | high |\n"
    "| builder | sonnet | medium |\n"
    "| builder, try 3 after a FAIL at review round 2 | opus | high |\n"
    "| `planner` (`agents/planner.md`) | sonnet | high |\n"
    "| general-purpose, `claude` | sonnet, by the default | model default |\n")
ROLE_RULES_WANT = {"Explore": "haiku", "claude-code-guide": "sonnet", "test-author": "sonnet",
                   "reviewer": "sonnet", "builder": "sonnet", "planner": "sonnet",
                   "general-purpose": "sonnet", "claude": "sonnet"}
# The refuter role is read-only and runs Opus by its own standing grant (decision plan-refuter). Its name is
# guard_core's REFUTER_ROLE, the one home of the name, read here and never typed. A guard_core with no such name
# reads as REFUTER_MISSING: a spawn of that name is then refused as a role with no grant, and refuter_name_check
# fails on the missing name itself (the same reading as the PowerShellScript cases).
REFUTER_MISSING = "<no REFUTER_ROLE in guard_core>"
_load_guard_module()  # sets sys.modules["guard_core"] for the read below
REFUTER = getattr(sys.modules["guard_core"], "REFUTER_ROLE", REFUTER_MISSING)


def refuter_name_check():
    """guard_core names the refuter role in REFUTER_ROLE, a non-empty string. Every refuter case reads that name
    from guard_core, so a guard_core without it fails this check and says so."""
    if REFUTER == REFUTER_MISSING:
        return False, "guard_core has no REFUTER_ROLE, the one home of the refuter role's name"
    if not isinstance(REFUTER, str) or not REFUTER.strip():
        return False, "guard_core.REFUTER_ROLE is %r, want a non-empty name" % (REFUTER,)
    return True, "guard_core.REFUTER_ROLE names the refuter role"


# The owner's real decision file: each role, with the first word of its Model cell.
ROLE_REAL_WANT = {"Explore": "haiku", "claude-code-guide": "sonnet", "test-author": "sonnet",
                  "reviewer": "sonnet", "record-writer": "haiku", "builder": "sonnet", "Plan": "opus",
                  "designer": "opus", "design-reviewer": "sonnet", REFUTER: "opus", "general-purpose": "sonnet",
                  "claude": "sonnet"}
# Bytes that are not text, so no reader can take the decision file as a table.
ROLE_TABLE_UNREADABLE = b"# Agent model cap\n\xff\xfe\x80 not text\n"


def role_table(name, table=None, agents=(), files=None):
    """A pointer checkout under this run's folder, and its decision file when `table` is given: text,
    or bytes that are not text. Each name in `agents` gets an agents/ file whose frontmatter `name` is
    that name, so the guard reads it as a real role. `files` maps each agents/ file name to its body:
    text, or bytes that are not text, for a case that needs an exact file. Returns the checkout's folder."""
    pointer = os.path.join(ROOT, "rolepointer", name)
    os.makedirs(pointer, exist_ok=True)
    if table is not None:
        path = os.path.join(pointer, "docs", "decisions", "agent-model-cap.md")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(table if isinstance(table, bytes) else table.encode("utf-8"))
    for role in agents:
        write(os.path.join(pointer, "agents", role.lower() + ".md"), "---\nname: %s\n---\n# %s\n" % (role, role))
    for file_name, body in (files or {}).items():
        path = os.path.join(pointer, "agents", file_name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(body if isinstance(body, bytes) else body.encode("utf-8"))
    return pointer


def role_config(name, pointer):
    """A config folder whose global rules name the pointer checkout `pointer`, by its `@<path>/CLAUDE.md` line."""
    config = os.path.join(ROOT, "rolecfg", name)
    write(os.path.join(config, "CLAUDE.md"), "@%s/CLAUDE.md\n" % slash(pointer))
    return config


ROLE_REAL_CFG = role_config("real", REPO)
ROLE_MISSING_CFG = role_config("missing", role_table("missing"))
ROLE_UNREADABLE_CFG = role_config("unreadable", role_table("unreadable", ROLE_TABLE_UNREADABLE))
ROLE_LIVE_POINTER = role_table("live", ROLE_TABLE_TEST_AUTHOR_HAIKU)
ROLE_LIVE_CFG = role_config("live", ROLE_LIVE_POINTER)
ROLE_RULES_POINTER = role_table("rules", ROLE_TABLE_RULES)
# The repository's builder pins sonnet, so a case that needs a builder with no model pin reads this fixture folder.
ROLE_UNPINNED_POINTER = role_table("unpinned", ROLE_TABLE_RULES, agents=("builder",))
ROLE_UNPINNED_CFG = role_config("unpinned", ROLE_UNPINNED_POINTER)
# A role with no row, and an agent file that pins its model: the spawn fill has no row to fill from, so the pin answers.
# The default role's pin is the only difference from the folder beside it, which has no agent file that pins it.
ROLE_NO_ROW_PIN_CFG = role_config("norowpin", role_table(
    "norowpin", ROLE_TABLE_TEST_AUTHOR_HAIKU,
    files={"general-purpose.md": "---\nname: general-purpose\nmodel: haiku\n---\n# general-purpose\n"}))
ROLE_NO_ROW_UNPINNED_CFG = role_config("norowunpinned", role_table(
    "norowunpinned", ROLE_TABLE_TEST_AUTHOR_HAIKU, agents=("reviewer",)))


def role_input(role, model, prompt):
    """A spawn's tool input. `role` and `model` are left out when they are None."""
    spawn = {"prompt": prompt}
    if role is not None:
        spawn["subagent_type"] = role
    if model is not None:
        spawn["model"] = model
    return spawn


def role_case(config, spawn, tool="Agent", env=None):
    """The case decide() judges for one spawn. decide() leaves the guard's stdout on it as case["stdout"]."""
    return {"raw": None, "tool": tool, "tool_input": spawn, "cwd": None, "session": None,
            "env_path": None, "config": config, "env": env, "transcript": None, "agent_id": None,
            "agent_type": None, "event": None, "stop_active": False, "no_root": False,
            "max_seconds": None, "temp": None, "process_cwd": None}


def role_spawn(config, spawn, tool="Agent", env=None):
    """Judge one spawn under `config`, as decide() judges a case, and return (decision, reason)."""
    return decide(role_case(config, spawn, tool, env))


def role_model_refuse(name, role, model, prompt, tool="Agent", config=ROLE_REAL_CFG, carries=(ROLE_REMEDY,),
                      lacks=ROLE_LACKS + ROLE_NAMING, env=None):
    add(name, "deny", ROLE_MODEL_RULE, tool=tool, config=config, env=env, carries=carries, lacks=lacks,
        **role_input(role, model, prompt))


def role_model_allow(name, role, model, prompt, tool="Agent", config=ROLE_REAL_CFG, env=None):
    add(name, "allow", tool=tool, config=config, env=env, **role_input(role, model, prompt))


def role_opus_refuse(name, role, model, prompt, tool="Agent", config=ROLE_REAL_CFG, carries=(), lacks=()):
    """A spawn above its row on Opus or Fable is refused under agent-model-cap, not this rule (one rule for both models).
    A held model or an override lifts it, so the case is not never-lifted."""
    add(name, "deny", "agent-model-cap", tool=tool, config=config, carries=carries, lacks=(ROLE_MODEL_RULE,) + tuple(lacks),
        **role_input(role, model, prompt))


def role_floor_refuse(name, role, model, prompt, tool="Agent", config=ROLE_REAL_CFG, carries=(), lacks=()):
    """A spawn below its role's floor is refused under agent-model-floor, before the row is read. Sonnet is the floor
    for every role but Explore and record-writer (owner, Dec 13 2026)."""
    add(name, "deny", "agent-model-floor", tool=tool, config=config, carries=carries, lacks=lacks,
        **role_input(role, model, prompt))


# ---- B: a model above its role's row is denied. The reason holds the remedy and no other target.
# The Dec 13 2026 table: test-author, reviewer and claude-code-guide run sonnet, so a sonnet spawn of each is at its row.
role_model_allow("role-model: test-author on sonnet is allowed (its row is sonnet)", "test-author", "sonnet",
          "Write the failing cases.")
role_model_allow("role-model: the same spawn as a Task on sonnet is allowed", "test-author", "sonnet",
          "Write the failing cases.", tool="Task")
role_model_allow("role-model: reviewer on sonnet with no round line is allowed (its row is sonnet)",
          "reviewer", "sonnet", "Check the diff for typos.")
# The marker is a reviewer's remedy only. A test-author on Haiku is refused by the floor, and the floor's reason names
# no round marker, so no agent reads one as a way past the floor.
role_floor_refuse("role-model: test-author on haiku with a Round 2 of 3 line is floor-denied, with no round marker",
          "test-author", "haiku", "Round 2 of 3. Write the failing cases.",
          carries=("Sonnet is the floor for this role",), lacks=ROLE_LACKS + (ROUND_MARKER,) + FREE_ROUND_MARKERS)
role_model_allow("role-model: reviewer on sonnet with a Round 1 of 3 line is allowed (round 1 runs on the row)",
          "reviewer", "sonnet", "Round 1 of 3. Check the diff for typos.")
role_model_refuse("role-model: record-writer on sonnet is denied", "record-writer", "sonnet", "Record the decision.")
role_model_allow("role-model: claude-code-guide on sonnet is allowed (its row is sonnet)", "claude-code-guide", "sonnet",
          "How do the hooks load?")
role_model_allow("role-model: test-author on the full sonnet id is allowed", "test-author", "claude-sonnet-5-5",
          "Write the failing cases.")
# A model the table does not rank is above any row below opus: fail closed. Its rank is unruled, so none is guessed.
role_opus_refuse("role-model: fable on builder is denied under agent-model-cap, a model the table does not rank fails closed",
                 "builder", "fable", "Fix the failing case.")
role_opus_refuse("role-model: fable on test-author is denied under agent-model-cap, a model the table does not rank fails closed",
                 "test-author", "fable", "Write the failing cases.")
role_opus_refuse("role-model: claude-fable-5-1 on reviewer with no round line is denied under agent-model-cap, fails closed",
                 "reviewer", "claude-fable-5-1", "Check the diff for typos.")
# A role written with a capital letter or a trailing space is the same role, so it takes its row. The row is sonnet (owner,
# Dec 13 2026), so a sonnet spawn of any of these spellings is allowed. The row's model decides it, not the spelling.
role_model_allow("role-model: role Test-author on sonnet is allowed, matched to its row (sonnet)",
          "Test-author", "sonnet", "Write the failing cases.")
role_model_allow("role-model: role with a trailing space on sonnet is allowed, matched to its row (sonnet)",
          "test-author ", "sonnet", "Write the failing cases.")
role_model_allow("role-model: role Reviewer on sonnet with no round line is allowed, matched to its row (sonnet)",
          "Reviewer", "sonnet", "Check the diff for typos.")

# ---- B2: an Explore on Sonnet is denied unless the first `Audit:` on the brief's first non-blank line counts,
# with any text ahead of it (case-sensitive). Shiv's ruling: Nov 1 11:43 CST, page item 107, pick a.
role_model_refuse("role-model: Explore on sonnet with no marker is denied, and names the Audit: marker",
          "Explore", "sonnet", "Find where X is defined.", carries=(EXPLORE_MARKER,))
role_model_refuse("role-model: Explore on sonnet with Audit: on line 2 is denied (line 1 only counts)",
          "Explore", "sonnet", "Find where X is defined.\nAudit: check the glossary for meaning drift.",
          carries=(EXPLORE_MARKER,))
# Re-pointed from an allow case (shiv, Nov 1 11:43 CST, page item 107, pick a): plain prose on line 1 is not the marker.
role_model_refuse("role-model: Explore on sonnet whose first line is plain prose is denied",
          "Explore", "sonnet", "Audit the glossary for meaning drift.", carries=(EXPLORE_MARKER,))
role_model_refuse("role-model: Explore on sonnet with lowercase audit: on line 1 is denied (case-sensitive)",
          "Explore", "sonnet", "audit: check the glossary for meaning drift.", carries=(EXPLORE_MARKER,))
# The marker lifts only a Sonnet Explore. A model the table does not rank is still refused, and its reason names no
# marker.
role_opus_refuse("role-model: Explore on fable with Audit: on line 1 is denied under agent-model-cap, reason names no marker",
                 "Explore", "fable", "Audit: check the glossary for meaning drift.", lacks=ROLE_LACKS + (EXPLORE_MARKER,))

# ---- C: at or below the row passes. An Opus spawn above its row is refused under agent-model-cap (rule 9d).
# An Explore on Sonnet passes when the first `Audit:` on the brief's first non-blank line counts, with any text ahead
# of it. An Explore on Haiku passes with no marker. (shiv, Nov 1 11:43 CST, page item 107, pick a)
role_model_allow("role-model: Explore on sonnet with Audit: on line 1 is allowed", "Explore", "sonnet",
           "Audit: check the glossary for meaning drift.")
role_model_allow("role-model: Explore on sonnet with **Audit:** on line 1 is allowed (markup ahead of the marker)",
           "Explore", "sonnet", "**Audit:** check the glossary for meaning drift.")
role_model_allow("role-model: Explore on sonnet with prose ahead of Audit: on line 1 is allowed", "Explore", "sonnet",
           "Please read the Audit: docs section.")
role_model_allow("role-model: Explore on haiku is allowed, with no marker", "Explore", "haiku",
           "Find where X is defined.")
# An Explore on Opus is refused with no Audit: marker; the marker grants Sonnet only, never Opus
# (item 137 pick a, narrowed by the owner, 22:29 CST Dec 13, 2026; decision agent-model-cap).
role_opus_refuse("role-model: Explore on opus with no marker is denied under agent-model-cap (item 137, narrowed 22:29 CST Dec 13 2026)", "Explore", "opus",
               "Find where X is defined.")
# The Audit: marker lifts an Explore to Sonnet only. Opus stays above an Explore's ceiling with the marker (owner, Dec 13 2026).
role_opus_refuse("role-model: Explore on opus with Audit: on line one is denied under agent-model-cap (the marker lifts only to sonnet)",
               "Explore", "opus", "Audit: check the glossary for meaning drift.")
# The Explore role matches with no regard to case or padding (role_model_check), so the Audit: lift on Sonnet must too.
role_model_allow("role-model: explore in lowercase on sonnet with Audit: on line one is allowed", "explore", "sonnet",
           "Audit: check X")
role_model_allow("role-model: Explore padded with spaces on sonnet with Audit: on line one is allowed", " Explore ", "sonnet",
           "Audit: check X")
role_model_allow("role-model: reviewer on sonnet with a Round 2 of 3 line is allowed", "reviewer", "sonnet",
           "Round 2 of 3. Re-check the diff.")
role_model_allow("role-model: reviewer on sonnet with a Round 3 of 3 line is allowed", "reviewer", "sonnet",
           "Round 3 of 3. Re-check the diff.")
# There is no fourth reviewer pass, so a sonnet spawn at its row is refused too.
add("role-model: reviewer on sonnet with a Round 4 of 3 line is denied (there is no round 4)", "deny", "roles-third-round-steps-up",
    tool="Agent", config=ROLE_REAL_CFG, carries="no reviewer round 4", **role_input("reviewer", "sonnet", "Round 4 of 3. Re-check the diff."))
# The row reads a round line on line three too: the same scan the step-up reads.
role_model_allow("role-model: reviewer on sonnet with a Round 2 of 3 line three is allowed", "reviewer", "sonnet",
           "Check the diff.\nThe lane is c204.\nRound 2 of 3. Re-check the diff.")
role_model_allow("role-model: builder on sonnet with no round line is allowed", "builder", "sonnet",
           "Fix the failing case.")
role_model_allow("role-model: designer on opus is allowed (standing grant)", "designer", "opus",
           "Draw the mockup.")
role_model_allow("role-model: a role not in the table on sonnet is allowed", "scout", "sonnet", "Look around.")
role_floor_refuse("role-model: test-author on haiku is floor-denied (its row is sonnet)", "test-author", "haiku",
           "Write the failing cases.", carries=("Sonnet is the floor for this role",))
role_floor_refuse("role-model: test-author on the full haiku id is floor-denied", "test-author", "claude-haiku-5-5",
           "Write the failing cases.", carries=("Sonnet is the floor for this role",))
role_model_refuse("role-model: Plan on sonnet is denied (below its opus row)", "Plan", "sonnet", "Plan the change.",
                  carries=("drop the model field, and the spawn hook fills it",))
# A row the fill cannot give: an opus row with no standing grant, so the fill puts no model (hook_fill_model reads no
# grant for builder). A sonnet builder is below that row, and its refusal names the role's model where the fillable
# call above names none. The floor does not reach a sonnet spawn, so this refusal is the agent-role-model one.
ROLE_BUILDER_OPUS_CFG = role_config("builderopus", role_table("builderopus", ROLE_TABLE_HEAD + "| builder | opus | high |\n"))
role_model_refuse("role-model: a builder whose row is opus with no grant is spawned on sonnet, denied below its row, and names the role's model",
                  "builder", "sonnet", "Fix the failing case.", config=ROLE_BUILDER_OPUS_CFG,
                  carries=("names a model below the one its role runs on (opus)", "Remedy: name the role's model: set the model field to opus"),
                  lacks=ROLE_LACKS + ("the spawn hook fills it",))
role_model_allow("role-model: general-purpose on sonnet is allowed", "general-purpose", "sonnet", "Find the file.")
role_model_allow("role-model: claude on sonnet is allowed", "claude", "sonnet", "Find the file.")
role_floor_refuse("role-model: claude-code-guide on haiku is floor-denied (its row is sonnet)", "claude-code-guide", "haiku",
           "How do the hooks load?", carries=("Sonnet is the floor for this role",))
role_opus_refuse("role-model: builder on opus with no round line is denied under agent-model-cap, not this rule",
               "builder", "opus", "Fix the failing case.")
role_opus_refuse("role-model: general-purpose on opus is denied under agent-model-cap, not this rule",
               "general-purpose", "opus", "Find the file.")
role_opus_refuse("role-model: test-author on opus is denied under agent-model-cap, not this rule",
               "test-author", "opus", "Write the failing cases.")
# A role with no row has no grant, so the Opus ceiling refuses it, and says so rather than asking (item 127 pick a).
role_opus_refuse("role-model: a role with no row on opus is denied under agent-model-cap, not asked (item 127)",
               "scout", "opus", "Look around.")
role_opus_refuse("role-model: reviewer on opus with Round 3 of 3 is denied under agent-model-cap (item 127)",
               "reviewer", "opus", "Round 3 of 3. Re-check the diff.")
# Standing grants stay allowed on Opus (rule 9d): Plan. The design reviewer has none, and it runs Sonnet at high effort.
# A builder's third round has no grant, so its Opus spawn is refused like any builder's.
role_model_allow("role-model: Plan on opus is allowed (standing grant)", "Plan", "opus", "Plan the change.")
role_opus_refuse("role-model: design-reviewer on opus is refused (no standing grant, ruling 15:49 CST Dec 12, 2026)",
                 "design-reviewer", "opus", "Review the mockup.")
role_model_allow("role-model: design-reviewer on sonnet is allowed (its row, the control beside the refusal)", "design-reviewer",
                 "sonnet", "Review the mockup.")
role_opus_refuse("role-model: builder on opus with Round 3 of 3 is denied under agent-model-cap (no builder grant)",
                 "builder", "opus", "Round 3 of 3. Finish the fix.")
# The refuter's grant (page item 279, pick d): an Agent or Task spawn on Opus is allowed. Failure class: a false deny,
# the spawn refused above its row, and a false allow, a reviewer or a near-miss name given the grant (the controls below).
for _tool, _model in (("Agent", "opus"), ("Task", "claude-opus-5-5")):
    role_model_allow("role-model: %s refuter on %s is allowed (standing grant)" % (_tool, _model), REFUTER, _model,
                     "Refute the plan.", tool=_tool)
# Controls, green on the old code too: a reviewer on Opus stays refused, and a near-miss of the role name earns no grant.
role_opus_refuse("role-model: reviewer on opus with no round line is still denied (the refuter grant is not a reviewer's)",
                 "reviewer", "opus", "Check the diff for typos.")
for _near in (REFUTER + "s", REFUTER.title()):
    role_opus_refuse("role-model: a near-miss of the refuter role, %s, on opus is denied (no standing grant)" % _near,
                     _near, "opus", "Refute the plan.")

# ---- H: a Workflow agent() call faces the role row and the Opus ceiling, as an Agent spawn does (decision agent-model-cap).
# The guard reads each agent() call in the script and judges its agentType and model as an Agent spawn is judged: the
# Opus ceiling (agent-model-cap) and the role row (agent-role-model). The Audit: marker counts on the brief's first line
# only. Failure classes: a false allow (an above-row agent() call in a script passes); a false deny (a comment, a string
# or a template literal hides the brief or the model, or the marker is read past line 1).
def workflow_refuse(name, script, rule="agent-model-cap", carries=(), lacks=(), env=None):
    """A Workflow script whose agent() call is above its role's row: denied under `rule`. `env` is the environment
    the guard run gets, for a case that must hold under a set or an unset default."""
    add(name, "deny", rule, tool="Workflow", config=ROLE_REAL_CFG, carries=carries, lacks=lacks, env=env,
        script=script)


def workflow_allow(name, script, env=None):
    add(name, "allow", tool="Workflow", config=ROLE_REAL_CFG, env=env, script=script)


# The served model is the Workflow default, not the parent's model. A no-model Workflow agent() call
# refuses under agent-role-model when its literal role's row differs from that default. A builder or general-purpose
# call on a sonnet default runs sonnet, which is its row, so it allows. The row is read through the pointer checkout, so
# each case runs under ROLE_REAL_CFG; with no pointer the rule stands down. A model in a variable, a shorthand, a spread
# or a ternary agentType stays allowed in the rule 9 step-up cases, since the static read cannot see the model or the role.
# Failure class: a false alarm (a no-model builder or general-purpose call is refused on a sonnet default); a false allow
# (a no-model Explore, reviewer, test-author or record-writer call on a sonnet default runs above its row).
for _name, _script in (
        ("reviewer Round 1", _step_flow("'Round 1 of 3. Check the diff.'", "agentType: 'reviewer'")),
        ("reviewer with the prompt in a variable", _step_flow("brief", "agentType: 'reviewer'")),
        ("reviewer with a concatenated prompt", _step_flow("'Round 2 of 3. ' + rest", "agentType: 'reviewer'")),
        ("reviewer whose marker is only interpolated", _step_flow("`${'Round 2 of 3.'} Re-check.`", "agentType: 'reviewer'")),
        ("reviewer whose round number is interpolated", _step_flow("`Round ${n} of 3. Re-check.`", "agentType: 'reviewer'")),
        ("reviewer whose marker is split by an interpolation", _step_flow("`Round 2${x} of 3. Re-check.`", "agentType: 'reviewer'")),
        ("reviewer Round 1 in an interpolated template", _step_flow("`Round 1 of 3. Branch ${b}`", "agentType: 'reviewer'")),
        ("prose round 2 only", _step_flow("'The round 2 of 3 notes are in the record.'", "agentType: 'reviewer'")),
        ("reviewer with a fix verifier in a variable brief",
         "const brief = '%s. Re-check the diff.';\n" % FIX_VERIFIER + _step_flow("brief", "agentType: 'reviewer'"))):
    workflow_allow("floor step-up: Workflow %s, with no model, is allowed under a sonnet default (its row is sonnet)" % _name,
                   _script, env=WORKFLOW_SONNET)
workflow_allow("floor step-up: Workflow builder Round 3, with no model, is allowed under a sonnet default",
               _step_flow("'Round 3 of 3. Finish the fix.'", "agentType: 'builder'"), env=WORKFLOW_SONNET)
# The sonnet default: builder and general-purpose serve their own row (allow); a row below sonnet refuses (deny).
for _role in ("builder", "general-purpose"):
    workflow_allow("role-model: Workflow %s, with no model, is allowed under a sonnet default" % _role,
                   _step_flow("'Do the task.'", "agentType: '%s'" % _role), env=WORKFLOW_SONNET)
for _role in ("reviewer", "test-author"):
    workflow_allow("role-model: Workflow %s, with no model, is allowed under a sonnet default (its row is sonnet)" % _role,
                   _step_flow("'Do the task.'", "agentType: '%s'" % _role), env=WORKFLOW_SONNET)
for _role in ("Explore", "record-writer"):
    workflow_refuse("role-model: Workflow %s, with no model, is denied under a sonnet default" % _role,
                    _step_flow("'Do the task.'", "agentType: '%s'" % _role), rule="agent-role-model",
                    env=WORKFLOW_SONNET)
# The unset default: the served model is unknown, so every row role refuses with no model.
for _role in ("builder", "Explore", "reviewer", "test-author", "record-writer"):
    workflow_refuse("role-model: Workflow %s, with no model, is denied when the Workflow default is unset (served model unknown)"
                    % _role, _step_flow("'Do the task.'", "agentType: '%s'" % _role), rule="agent-role-model",
                    env=WORKFLOW_UNSET)
# The haiku default: a row equal to the default allows (Explore); a row that differs from it refuses (builder).
workflow_allow("role-model: Workflow Explore, with no model, is allowed under a haiku default",
               _step_flow("'Find where X is defined.'", "agentType: 'Explore'"), env=WORKFLOW_HAIKU)
workflow_refuse("role-model: Workflow builder, with no model, is denied under a haiku default",
                _step_flow("'Do the task.'", "agentType: 'builder'"), rule="agent-role-model", env=WORKFLOW_HAIKU)
# Scanner traps on the no-model path (finding F7): a comment opener in a string, a lone quote, a multi-line template.
workflow_refuse("role-model: Workflow Explore, with no model and a comment opener inside its prompt, is denied under a sonnet default",
                _step_flow("'Find where the /* opener is set.'", "agentType: 'Explore'"), rule="agent-role-model",
                env=WORKFLOW_SONNET)
workflow_refuse("role-model: Workflow Explore, with no model and a lone quote in its prompt, is denied under a sonnet default",
                _step_flow("\"Find the owner's file.\"", "agentType: 'Explore'"), rule="agent-role-model", env=WORKFLOW_SONNET)
workflow_refuse("role-model: Workflow Explore, with no model and a multi-line template prompt, is denied under a sonnet default",
                _step_flow("`Find where X\nis defined in the repo.`", "agentType: 'Explore'"), rule="agent-role-model",
                env=WORKFLOW_SONNET)


workflow_refuse("role-model: Workflow builder on opus with no round line is denied under agent-model-cap",
                _step_flow("'Fix the failing case.'", "agentType: 'builder', model: 'opus'"))
workflow_refuse("role-model: Workflow Explore on opus with no marker is denied under agent-model-cap",
                _step_flow("'Find where X is defined.'", "agentType: 'Explore', model: 'opus'"))
workflow_refuse("role-model: Workflow Explore on sonnet with no marker is denied under agent-role-model",
                _step_flow("'Find where X is defined.'", "agentType: 'Explore', model: 'sonnet'"),
                rule=ROLE_MODEL_RULE, carries=("set the model field to haiku", EXPLORE_MARKER), lacks=ROLE_LACKS)
# A sonnet row is named the same way. Opus never reaches this rule (agent-model-cap refuses it), so the model here is one the
# table does not rank.
workflow_refuse("role-model: Workflow builder on a model the table does not rank is denied and told to set sonnet",
                _step_flow("'Fix the failing case.'", "agentType: 'builder', model: 'gpt-5'"),
                rule=ROLE_MODEL_RULE, carries="set the model field to sonnet", lacks=ROLE_LACKS)
workflow_refuse("role-model: Workflow builder on opus as a prompt key is denied under agent-model-cap",
                "await agent({prompt: 'Fix the failing case.', agentType: 'builder', model: 'opus'});")
workflow_refuse("role-model: Workflow builder on opus with a lone quote in its brief is denied",
                _step_flow("\"Don't touch the tests. Fix the case.\"", "agentType: 'builder', model: 'opus'"))
workflow_refuse("role-model: Workflow builder on opus with a comment opener inside its brief is denied",
                _step_flow("'See https://example.test/a and /* keep going. Fix the case.'",
                           "agentType: 'builder', model: 'opus'"))
workflow_refuse("role-model: Workflow builder on opus in a multi-line template brief is denied",
                _step_flow("`Fix the failing case.\n// keep the old API\nDon't stop.`",
                           "agentType: 'builder', model: 'opus'"))
workflow_refuse("role-model: Workflow Explore on opus with Audit: on line two of a template is denied (line one only counts)",
                _step_flow("`Find where X is defined.\nAudit: check the glossary.`", "agentType: 'Explore', model: 'opus'"))
# At its row: a builder on sonnet is allowed.
workflow_allow("role-model: Workflow builder on sonnet is allowed (at its row)",
               _step_flow("'Fix the failing case.'", "agentType: 'builder', model: 'sonnet'"))
# Controls: the Audit: marker on line one lifts an Explore to Sonnet only (item 137 pick a,
# narrowed by the owner, 22:29 CST Dec 13, 2026; decision agent-model-cap), and a commented-out call is not a spawn.
workflow_refuse("role-model: Workflow Explore on opus with Audit: on line one is denied under agent-model-cap (the marker lifts only to sonnet)",
                _step_flow("'Audit: check the glossary for meaning drift.'", "agentType: 'Explore', model: 'opus'"))
workflow_allow("role-model: Workflow Explore on sonnet with Audit: on line one is allowed (item 137, narrowed 22:29 CST Dec 13 2026)",
               _step_flow("'Audit: check the glossary for meaning drift.'", "agentType: 'Explore', model: 'sonnet'"))
workflow_allow("role-model: a commented-out Workflow builder on opus is not a spawn and is allowed",
               "// agent('Fix the failing case.', {agentType: 'builder', model: 'opus'})\n"
               "await agent('Fix the failing case.', {agentType: 'builder', model: 'sonnet'});")

# ---- H2: a brief the scan cannot read grants nothing. A variable brief has no literal for the scan, and a spread
# before the options' literal keys hides them, so the Opus ceiling judges the call with no marker and refuses it
# (decision agent-model-cap). The markers below sit in the variable on purpose: the
# scan does not read them, so they are no grant. Failure class: a false allow (an above-row Opus spawn in a script
# passes because its brief or its options are not literal).
workflow_refuse("role-model: Workflow builder on opus with a variable brief holding a Round 3 marker is denied",
                "const brief = 'Round 3 of 3. Finish the fix.';\n"
                + _step_flow("brief", "agentType: 'builder', model: 'opus'"))
workflow_refuse("role-model: Workflow builder on opus with a template brief built from a variable is denied",
                "const who = 'the failing case';\n"
                + _step_flow("`Fix ${who}.`", "agentType: 'builder', model: 'opus'"))
workflow_refuse("role-model: Workflow builder on opus with a spread before its literal keys is denied",
                "const opts = {};\n"
                + _step_flow("`Fix the failing case.`", "...opts, agentType: 'builder', model: 'opus'"))
# The control: the same variable brief on the builder's own row is allowed.
workflow_allow("role-model: Workflow builder on sonnet with a variable brief is allowed (at its row)",
               "const brief = 'Fix the failing case.';\n"
               + _step_flow("brief", "agentType: 'builder', model: 'sonnet'"))

# H3: a refusal for a brief the scan cannot read names the remedy that makes it readable, a literal string. One
# constant holds the words, so each refusal of a variable brief carries the same remedy.
BRIEF_LITERAL_REMEDY = "write the brief as a literal string so the marker is readable"
# A builder on Opus gets no grant from a readable brief, so its refusal names no literal-brief remedy: the remedy
# would tell the builder that a marker lifts it.
workflow_refuse("role-model: Workflow builder on opus with a variable brief is denied and names no literal-brief remedy",
                "const brief = 'Fix the failing case.';\n"
                + _step_flow("brief", "agentType: 'builder', model: 'opus'"),
                lacks=BRIEF_LITERAL_REMEDY)
# The same refusal for a capitalised agentType. The guard reads `Builder` as the builder role, so it names no
# literal-brief remedy, as the lower-case form does above.
workflow_refuse("role-model: Workflow Builder on opus with a variable brief is denied and names no literal-brief remedy",
                "const brief = 'Fix the failing case.';\n"
                + _step_flow("brief", "agentType: 'Builder', model: 'opus'"),
                lacks=BRIEF_LITERAL_REMEDY)
# An Explore on Opus gets no grant from its marker: the Audit marker lifts an Explore to Sonnet only. So its refusal names no
# literal-brief remedy, which would tell the author that a readable marker lifts it. The refusal still names the remedy that
# holds on every Opus refusal, dropping the model field.
workflow_refuse("role-model: Workflow Explore on opus with a variable brief is denied and names no literal-brief remedy",
                "const brief = 'Audit: check the glossary for meaning drift.';\n"
                + _step_flow("brief", "agentType: 'Explore', model: 'opus'"),
                carries=("drop the model field",), lacks=BRIEF_LITERAL_REMEDY)
workflow_refuse("role-model: Workflow Explore on sonnet with a variable brief is denied under agent-role-model and names the literal-brief remedy",
                "const brief = 'Audit: check the glossary for meaning drift.';\n"
                + _step_flow("brief", "agentType: 'Explore', model: 'sonnet'"),
                rule=ROLE_MODEL_RULE, carries=BRIEF_LITERAL_REMEDY, lacks=ROLE_LACKS)

# H4: a call whose agentType the scan cannot read is skipped, not judged as general-purpose (guard.py spawn_inputs).
# A shorthand agentType in a `for (const agentType of [...])` loop of string literals is read from the loop, one spawn per role, and
# each spawn is judged as a plain spawn is (decision agent-model-cap). The design reviewer runs Sonnet and has no Opus grant (ruling
# 15:49 CST Dec 12, 2026), so the loop's design-reviewer spawn is refused on opus, while its designer spawn is not. The refusal names
# the loop's line and the role. The loop starts on line 3, below a two-line template literal, so a count that drops the lines a
# string holds names line 1 and fails here.
workflow_refuse("role-model: Workflow designer and design-reviewer on opus in a shorthand agentType loop is denied for the design reviewer",
                "const note = `one\ntwo`;\n"
                "for (const agentType of ['designer', 'design-reviewer']) agent(`Review the screen.`, {agentType, model: 'opus'});",
                carries="The loop at line 3 of the script binds the role design-reviewer.")
# The `agentType: role` form binds the key to the loop's variable, so the loop's literal roles are read the same way: refused.
workflow_refuse("role-model: Workflow agentType: role loop over a literal design-reviewer on opus is denied",
                "for (const role of ['design-reviewer']) agent(`Review the screen.`, {agentType: role, model: 'opus'});")
# The designer's row is opus, so a loop of the designer alone is allowed: each spawn is judged on its own row.
workflow_allow("role-model: Workflow designer-only loop on opus, a shorthand agentType, is allowed (the designer's row is opus)",
               "for (const agentType of ['designer']) agent(`Review the screen.`, {agentType, model: 'opus'});")
# Two loops that bind one name, each over its own role: the designer on opus, then the design reviewer on sonnet. Each call is judged
# by its own loop's role, so both are allowed. Read as one set of roles, the designer's call would be judged as a design reviewer on
# opus, and refused.
workflow_allow("role-model: Workflow designer on opus, then design-reviewer on sonnet, in two loops over one agentType, is allowed",
               "for (const agentType of ['designer']) agent(`Review the screen.`, {agentType, model: 'opus'});\n"
               "for (const agentType of ['design-reviewer']) agent(`Review the screen.`, {agentType, model: 'sonnet'});")
# A role list held in a variable is not a literal, so the loop is unread and its call is allowed (pinned to main, as the variable
# agentType case below it is).
workflow_allow("role-model: Workflow loop over a variable role list on opus, a shorthand agentType, is allowed (pinned to main)",
               "const roles = ['designer', 'design-reviewer'];\n"
               "for (const agentType of roles) agent(`Review the screen.`, {agentType, model: 'opus'});")
# The `.map` and `.forEach` forms of a literal role list bind the name to each role, as the for-of loop does: the designer-only
# map is allowed on opus, and a design reviewer in a forEach is refused on opus.
workflow_allow("role-model: Workflow designer-only map on opus, a shorthand agentType, is allowed (the designer's row is opus)",
               "['designer'].map((agentType) => agent(`Review the screen.`, {agentType, model: 'opus'}));")
workflow_refuse("role-model: Workflow design-reviewer in a forEach on opus, a shorthand agentType, is denied",
                "['design-reviewer'].forEach((agentType) => agent(`Review the screen.`, {agentType, model: 'opus'}));")
# The same literal role list through `.map` binds the name as the forEach does, so the map callback is refused too, in both
# its parenthesised and its bare-parameter shapes. Without `map` in the loop read, each one is allowed.
workflow_refuse("role-model: Workflow design-reviewer in a map on opus, a shorthand agentType, is denied",
                "['design-reviewer'].map((agentType) => agent(`Review the screen.`, {agentType, model: 'opus'}));")
workflow_refuse("role-model: Workflow design-reviewer in a map with a bare arrow parameter on opus, a shorthand agentType, is denied",
                "['design-reviewer'].map(agentType => agent(`Review the screen.`, {agentType, model: 'opus'}));")
# The `.flatMap` callback is read with the same loop shapes: an async function parameter binds the name, so the design reviewer is refused.
workflow_refuse("role-model: Workflow design-reviewer in a flatMap with an async function on opus, a shorthand agentType, is denied",
                "['design-reviewer'].flatMap(async function (agentType) { return agent(`Review the screen.`, {agentType, model: 'opus'}); });")
# A spread of an object the scan cannot read hides the agentType, so the call is skipped and not judged as general-purpose.
workflow_allow("role-model: Workflow opus agent() with a spread and no literal agentType is skipped, and allowed",
               "const base = {};\n"
               "await agent(`Fix the failing case.`, {...base, model: 'opus'});")
# The boundary pair: a literal agentType after the same spread is read, and the Opus ceiling refuses it.
workflow_refuse("role-model: Workflow builder on opus after a spread of base with a literal agentType is denied",
                "const base = {};\n"
                "await agent(`Fix the failing case.`, {...base, agentType: 'builder', model: 'opus'});")

# ---- H5: a Workflow agent() call that names NO model is refused when its literal agentType has a row in the role table
# (decision agent-model-cap, the row `teammates, Workflow agent()`). With no model the call runs the parent's model: the
# a run of 13 Explore agents went to sonnet at xhigh this way. Each deny runs under a set default and under an unset
# one, so neither the default nor the agent file's pin lets the call through. The static read skips a call
# whose agentType it cannot read, and a call with no agentType has no row, so those are allowed.
# Failure classes: a false allow (a no-model call with a row runs the parent's model); a false deny (a call with no
# agentType, or an agentType the scan cannot read, is refused).
_FORBIDDEN_FRAGMENTS = tuple(fragment for fragment in FORBIDDEN_IN_A_REASON if fragment)
for _label, _env in (("default sonnet", SONNET_DEFAULT), ("default unset", UNSET_DEFAULT)):
    for _role in ("Explore", "reviewer", "test-author", "builder"):
        workflow_refuse("role-model: Workflow %s agent() with no model is denied under agent-role-model (%s)"
                        % (_role, _label),
                        _step_flow("'Do the task.'", "agentType: '%s'" % _role), rule=ROLE_MODEL_RULE,
                        lacks=ROLE_LACKS, env=_env)
# The remedy names the role's model from the table (the builder row is sonnet), and no FORBIDDEN_IN_A_REASON fragment.
# The haiku rows (Explore, reviewer, test-author) have no such case: their remedy names haiku, which this case's lacks list
# holds. REASON_MAY_NAME (s30130-rule9.py) lets the agent-role-model reason name haiku, so a haiku-row case needs a lacks
# list without it.
workflow_refuse("role-model: Workflow builder agent() with no model names the role's model (sonnet) as the remedy",
                _step_flow("'Fix the failing case.'", "agentType: 'builder'"), rule=ROLE_MODEL_RULE,
                carries=(ROLE_DEFAULT_REMEDY,), lacks=ROLE_LACKS + _FORBIDDEN_FRAGMENTS, env=UNSET_DEFAULT)
# Controls: a call on its own row, and a call with no agentType, are allowed with no default set.
workflow_allow("role-model: Workflow Explore agent() on haiku is allowed, its own row",
               _step_flow("'Find where X is defined.'", "agentType: 'Explore', model: 'haiku'"), env=UNSET_DEFAULT)
workflow_allow("role-model: Workflow builder agent() on sonnet is allowed, its own row",
               _step_flow("'Fix the failing case.'", "agentType: 'builder', model: 'sonnet'"), env=UNSET_DEFAULT)
workflow_allow("role-model: Workflow call with no agentType and no options object is allowed",
               "await agent('Find the file.');", env=UNSET_DEFAULT)
workflow_allow("role-model: Workflow call with no agentType and an empty options object is allowed",
               "await agent('Find the file.', {});", env=UNSET_DEFAULT)
workflow_allow("role-model: Workflow prompt-key call with no agentType and no model is allowed",
               "await agent({prompt: 'Find the file.'});", env=UNSET_DEFAULT)
# An agentType held in a variable is unread, so the static read skips the call and it is allowed. A build that reads
# the variable changes this case.
workflow_allow("role-model: Workflow agent() whose agentType is a variable and names no model is allowed (pinned to main)",
               "const t = 'builder';\nawait agent('Fix the failing case.', {agentType: t});", env=UNSET_DEFAULT)


def workflow_opus_override_check():
    """The owner's typed override lifts the Opus refusal of a Workflow builder whose brief is a variable: refused with
    no override, allowed under it, and refused again once the one-act override is spent."""
    config, session = role_config("ov-workflow-opus", REPO), "role-ov-workflow-opus"
    script = "const brief = 'Fix the failing case.';\n" + _step_flow("brief", "agentType: 'builder', model: 'opus'")

    def call(seconds):
        return ov_call("Workflow", {"script": script}, NOGIT, config, session, seconds)

    ok, why = ov_story([("no override", lambda: call(0), "deny", "agent-model-cap")])
    if not ok:
        return False, why
    note = ov_type(config, session, "override")
    ok, why = ov_story([
        ("under the typed override", lambda: call(60), "allow", "agent-model-cap"),
        ("the override spent", lambda: call(120), "deny", "agent-model-cap"),
    ], note)
    if not ok:
        return False, why
    return True, "refused with no override, allowed under the typed override, refused again once spent"

# ---- D: no model. A call that names no model gets its row's model (section L, the fill), so the default env decides only a
# spawn with no row: a spawn with no role has none, and is refused whatever the default is.
role_model_refuse("role-model: a spawn with no role and no model is denied when the default is unset",
          None, None, "Find the file.", config=ROLE_UNPINNED_CFG, carries=(ROLE_DEFAULT_REMEDY,), lacks=ROLE_LACKS,
          env=UNSET_DEFAULT)
role_model_allow("role-model: a Task builder with no model is allowed when the default is unset, its row fills sonnet",
          "builder", None, "Fix the failing case.", tool="Task", config=ROLE_UNPINNED_CFG, env=UNSET_DEFAULT)
role_model_allow("role-model: builder with no model is allowed when the default is empty, its row fills sonnet",
          "builder", None, "Fix the failing case.", config=ROLE_UNPINNED_CFG, env=EMPTY_DEFAULT)
role_model_allow("role-model: builder with no model is allowed when the default is sonnet",
           "builder", None, "Fix the failing case.", config=ROLE_UNPINNED_CFG, env=SONNET_DEFAULT)
role_model_allow("role-model: reviewer with no model is allowed when the default is unset (its file pins sonnet)",
           "reviewer", None, "Check the diff for typos.", env=UNSET_DEFAULT)
role_model_allow("role-model: test-author with no model is allowed when the default is unset (its file pins sonnet)",
           "test-author", None, "Write the failing cases.", env=UNSET_DEFAULT)
role_model_allow("role-model: a spawn with no role and no model is allowed when an agent file pins the role and no row names it",
           None, None, "Find the file.", config=ROLE_NO_ROW_PIN_CFG, env=UNSET_DEFAULT)
role_model_refuse("role-model: a spawn with no role and no model is denied when no row names the role and no agent file pins it",
          None, None, "Find the file.", config=ROLE_NO_ROW_UNPINNED_CFG, carries=(ROLE_DEFAULT_REMEDY,), lacks=ROLE_LACKS,
          env=UNSET_DEFAULT)

# ---- E: a decision file that cannot be read fails open. The spawn passes, and the rule never denies.
role_model_allow("role-model: a missing decision file fails open for test-author on sonnet",
           "test-author", "sonnet", "Write the failing cases.", config=ROLE_MISSING_CFG)
role_model_allow("role-model: an unreadable decision file fails open for reviewer on sonnet",
           "reviewer", "sonnet", "Check the diff for typos.", config=ROLE_UNREADABLE_CFG)
role_model_allow("role-model: no pointer line fails open for test-author on sonnet",
           "test-author", "sonnet", "Write the failing cases.", config=CFG)
role_model_allow("role-model: a missing decision file never denies a builder with no model",
           "builder", None, "Fix the failing case.", config=ROLE_MISSING_CFG, env=UNSET_DEFAULT)


# ---- F: the owner's override and the role row (item 127 pick a, Nov 1 17:25 CST; item 137 pick a, Nov 1 18:38 CST,
# narrowed by the owner, 22:29 CST Dec 13, 2026).
# A refusal of a spawn above its row is liftable by the general override, and so is the no-model refusal (ruling
# own-override-lifts-two-never-stay). An Explore on Opus and a test-author on Opus are lifted by their own opus grants.
# The test-author row is sonnet (owner, Dec 13 2026), so a sonnet spawn has no refusal to lift. An unranked model sits above
# every row, so the row refuses it under agent-role-model, and an override lifts that one refusal.
ROLE_OV_TEST_AUTHOR = role_input("test-author", "sonnet", "Write the failing cases.")
ROLE_OV_ABOVE_ROW = role_input("test-author", "claude-mystery-9", "Write the failing cases.")
ROLE_OV_NO_MODEL = role_input("scribe", None, "Fix the failing case.")  # no row and no pin: no fill, so it refuses
ROLE_OV_UNSET = {"CLAUDE_CODE_SUBAGENT_MODEL": None}


def role_override_lift_check():
    """A test-author above its row is refused by the row. One override lifts that refusal once, then it refuses again."""
    config, session = role_config("ov-lift", REPO), "role-ov-lift"

    def call(seconds):
        return ov_call("Agent", dict(ROLE_OV_ABOVE_ROW), NOGIT, config, session, seconds)

    ok, why = ov_story([("no override", lambda: call(0), "deny", ROLE_MODEL_RULE)])
    if not ok:
        return False, why
    note = ov_type(config, session, "override")
    ok, why = ov_story([
        ("the first spawn, under the override", lambda: call(60), "allow", ROLE_MODEL_RULE),
        ("the next spawn, override spent", lambda: call(120), "deny", ROLE_MODEL_RULE),
    ], note)
    if not ok:
        return False, why
    return True, "refused by its row, lifted by one override, refused again once it was spent"


def role_override_no_model_check():
    """The no-model refusal offers the override, and one override the owner typed lifts it once (ruling
    own-override-lifts-two-never-stay, 14:34 CST Dec 26, 2026)."""
    config, session = role_config("ov-no-model", ROLE_UNPINNED_POINTER), "role-ov-no-model"

    def call(seconds):
        return ov_call("Agent", dict(ROLE_OV_NO_MODEL), NOGIT, config, session, seconds, env=ROLE_OV_UNSET)

    got, reason = call(0)
    problem = ov_want(got, reason, "deny", ROLE_MODEL_RULE)
    if problem:
        return False, "no model, no override: " + problem
    if "override " + ROLE_MODEL_RULE not in reason:
        return False, "the no-model refusal prints no override line: %s" % reason[-160:]
    for who, prompt, extra in (("role-ov-no-model-system", "override 15m", {"source": "system"}),
                               ("role-ov-no-model-service", "in service guard.py", None)):
        folder = role_config(who, ROLE_UNPINNED_POINTER)
        note, _ = ov_svc_type(folder, who, prompt, extra=extra)
        problem = ov_want(*ov_call("Agent", dict(ROLE_OV_NO_MODEL), NOGIT, folder, who, 30, env=ROLE_OV_UNSET),
                          "deny", ROLE_MODEL_RULE)
        if problem:
            return False, "no model under `%s`: %s; %s" % (prompt, problem, note or "typed")
    note = ov_type(config, session, "override")
    ok, why = ov_story([
        ("no model, under the override", lambda: call(60), "allow", ROLE_MODEL_RULE),
        ("no model, override spent", lambda: call(120), "deny", ROLE_MODEL_RULE),
    ], note)
    if not ok:
        return False, why
    return True, "the no-model refusal offered the override, which lifted it once"


def role_opus_explore_lift_check():
    """`opus 2h` lifts an Explore on Opus with no Audit: marker. The refusal is the Opus ceiling's (item 137 pick a, narrowed 22:29 CST Dec 13, 2026)."""
    config, session = ov_config("role-opus-explore"), "role-opus-explore"
    spawn = {"prompt": "Find where X is defined.", "model": "opus", "subagent_type": "Explore"}

    def call(seconds):
        return ov_call("Agent", dict(spawn), NOGIT, config, session, seconds)

    ok, why = ov_story([("no override", lambda: call(0), "deny", "agent-model-cap")])
    if not ok:
        return False, why
    note = ov_type(config, session, "opus 2h")
    ok, why = ov_story([("under opus 2h", lambda: call(60), "allow", "agent-model-cap")], note)
    if not ok:
        return False, why
    return True, "refused with no marker, lifted by opus 2h"


def role_opus_role_lift_check():
    """`opus test-authors 2h` lifts a test-author on Opus and no other role: a builder on Opus is still refused."""
    config, session = ov_config("role-opus-role"), "role-opus-role"
    author = {"prompt": "Write the failing cases.", "model": "opus", "subagent_type": "test-author"}
    builder = {"prompt": "Round 1 of 3. Start the fix.", "model": "opus", "subagent_type": "builder"}

    def call(seconds, spawn):
        return ov_call("Agent", dict(spawn), NOGIT, config, session, seconds)

    ok, why = ov_story([("test-author on opus, no override", lambda: call(0, author), "deny", "agent-model-cap")])
    if not ok:
        return False, why
    note = ov_type(config, session, "opus test-authors 2h")
    ok, why = ov_story([
        ("test-author on opus, under the grant", lambda: call(60, author), "allow", "agent-model-cap"),
        ("builder on opus, not covered by a test-author grant", lambda: call(120, builder), "deny", "agent-model-cap"),
    ], note)
    if not ok:
        return False, why
    return True, "the test-author grant lifted a test-author on opus, and not a builder on opus"


def role_opus_builder_third_try_lift_check():
    """A builder's third try on Opus has no standing grant: it is refused with no override, and `opus builders 2h`
    lifts it like any other builder spawn."""
    config, session = ov_config("role-opus-third"), "role-opus-third"
    third = {"prompt": "Round 3 of 3. Finish the fix.", "model": "opus", "subagent_type": "builder"}

    def call(seconds):
        return ov_call("Agent", dict(third), NOGIT, config, session, seconds)

    ok, why = ov_story([("builder third try on opus, no override", lambda: call(0), "deny", "agent-model-cap")])
    if not ok:
        return False, why
    note = ov_type(config, session, "opus builders 2h")
    ok, why = ov_story([
        ("builder third try on opus, under opus builders 2h", lambda: call(60), "allow", "agent-model-cap"),
    ], note)
    if not ok:
        return False, why
    return True, "a builder's third try on opus is refused with no override, and opus builders 2h lifts it"


ROLE_OVERRIDE_CHECKS = (
    ("role-model: an owner override lifts a test-author above its row once, then refuses again",
     role_override_lift_check),
    ("role-model: an owner override lifts the no-model refusal once",
     role_override_no_model_check),
    ("role-model: opus 2h lifts an Explore on opus with no Audit: marker (item 137, narrowed 22:29 CST Dec 13 2026)", role_opus_explore_lift_check),
    ("role-model: opus test-authors 2h lifts a test-author on opus, and no builder", role_opus_role_lift_check),
    ("role-model: opus builders 2h lifts a builder's third try on opus, which has no grant of its own",
     role_opus_builder_third_try_lift_check),
    ("role-model: the typed override lifts a Workflow builder on opus with a variable brief, once",
     workflow_opus_override_check),
)
for _label, _check in ROLE_OVERRIDE_CHECKS:
    LOG_CHECKS_EXTRA.append((_label, _check))


def role_model_reader():
    """The guard's table reader, or None when the guard has none (the checks then fail and say so)."""
    return getattr(_load_guard_module(), "role_model_table", None)


def role_real_table_check():
    """The owner's decision file reads to the rows the guard enforces: each role, with the first word of its Model cell."""
    reader = role_model_reader()
    if reader is None:
        return False, "the guard has no role_model_table(root) to read the decision file"
    try:
        table = reader(REPO) or {}
    except Exception as exc:
        return False, "reading the real decision file raised %r" % (exc,)
    wrong = sorted("%s reads %r, want %r" % (role, table.get(role), want)
                   for role, want in ROLE_REAL_WANT.items() if table.get(role) != want)
    if wrong:
        return False, "; ".join(wrong[:3])
    return True, "%d roles read from the real decision file, each to its row's first Model word" % len(
        ROLE_REAL_WANT)


def role_rules_check():
    """Qualifier rows name no role, and a plain row reads its first Model word."""
    reader = role_model_reader()
    if reader is None:
        return False, "the guard has no role_model_table(root) to read the decision file"
    try:
        table = reader(ROLE_RULES_POINTER)
    except Exception as exc:
        return False, "reading the decision file raised %r" % (exc,)
    if table != ROLE_RULES_WANT:
        return False, "the table reads as %r, want %r" % (table, ROLE_RULES_WANT)
    return True, "the qualifier rows add no role, and each plain row reads its first Model word"


def role_live_check():
    """The table is read at each spawn: a row edited between two spawns changes the second verdict."""
    spawn = role_input("test-author", "sonnet", "Write the failing cases.")
    first = role_spawn(ROLE_LIVE_CFG, spawn)
    if first[0] != "deny" or ROLE_MODEL_RULE not in first[1]:
        return False, "with the row at haiku the spawn is %s (%s), want a %s deny" % (
            first[0], first[1][:70], ROLE_MODEL_RULE)
    write(os.path.join(ROLE_LIVE_POINTER, "docs", "decisions", "agent-model-cap.md"),
          ROLE_TABLE_TEST_AUTHOR_SONNET)
    second = role_spawn(ROLE_LIVE_CFG, spawn)
    if second[0] != "allow":
        return False, "with the row edited to sonnet the spawn is %s (%s), want allow" % (
            second[0], second[1][:70])
    return True, "the same spawn is denied at haiku and allowed once its row is edited"


def role_unread_log_check(config, spawn, name):
    """An unread decision file allows the spawn, and writes exactly one noted line for this rule."""
    path = os.path.join(config, "guard.log")
    if os.path.exists(path):
        os.remove(path)
    got, reason = role_spawn(config, spawn)
    if got != "allow":
        return False, "the spawn with the %s file is %s (%s), want allow" % (name, got, reason[:70])
    if not os.path.exists(path):
        return False, "no guard.log was written for the %s file" % name
    with open(path, encoding="utf-8") as handle:
        lines = [line for line in handle.read().splitlines() if ROLE_MODEL_RULE in line]
    if len(lines) != 1:
        return False, "expected one %s line for the %s file, found %d" % (ROLE_MODEL_RULE, name, len(lines))
    fields = lines[0].split("\t")
    if len(fields) < 5 or fields[2] != "noted" or "unread" not in fields[3] or ROLE_MODEL_RULE not in fields[3]:
        return False, "the line does not read noted, with an unread %s rule: %r" % (ROLE_MODEL_RULE, lines[0])
    return True, "the %s file allows the spawn, and logs one noted unread line" % name


def role_unread_missing_check():
    return role_unread_log_check(ROLE_MISSING_CFG, role_input("test-author", "sonnet", "Write the failing cases."),
                                 "missing")


def role_unread_bad_check():
    return role_unread_log_check(ROLE_UNREADABLE_CFG, role_input("reviewer", "sonnet", "Check the diff for typos."),
                                 "unreadable")


# ---- G: role_has_model_pin(pointer_root, role) reads the missing-model default (rule part 2). It reads the agents/
# files in name order and stops at the first pin. An unreadable file ahead of the pin makes the answer None, which the
# guard reads as fail open. A file after the pin is never read. The unreadable file holds bytes that are not UTF-8: the
# suite runs as root, which reads any file whatever its mode.
ROLE_PIN_HAIKU = "---\nname: reviewer\nmodel: haiku\n---\n# reviewer\n"
ROLE_PIN_UNREADABLE = b"---\nname: scout\n\xff\xfe\x80 not text\n---\n"


def role_pin_check(pointer, want, what):
    """role_has_model_pin(pointer, "reviewer") gives `want` (True, False or None) for the agents/ folder there."""
    reader = getattr(_load_guard_module(), "role_has_model_pin", None)
    if reader is None:
        return False, "the guard has no role_has_model_pin(root, role) to read the agents folder"
    try:
        got = reader(pointer, "reviewer")
    except Exception as exc:
        return False, "reading the agents folder raised %r" % (exc,)
    if got is not want:
        return False, "%s: role_has_model_pin reads %r, want %r" % (what, got, want)
    return True, "%s: role_has_model_pin reads %r" % (what, want)


def role_pin_first_check():
    """A pinned file sorts first, so the reader stops there and never reads the unreadable file after it."""
    pointer = role_table("pin-first", files={"a.md": ROLE_PIN_HAIKU, "b.md": ROLE_PIN_UNREADABLE})
    return role_pin_check(pointer, True, "a pinned a.md sorts before an unreadable b.md")


def role_pin_unreadable_first_check():
    """An unreadable file sorts first, so the read fails there, before the pin after it is reached."""
    pointer = role_table("pin-unreadable-first", files={"a.md": ROLE_PIN_UNREADABLE, "b.md": ROLE_PIN_HAIKU})
    return role_pin_check(pointer, None, "an unreadable a.md sorts before a pinned b.md")


# ---- G2: role_has_model_pin reads a pin's value through frontmatter_scalar (decision agent-model-cap). A value that is
# only a comment, an unquoted `~` or `null`, or empty holds no model, so its line is no pin. A bare name, or a quoted
# name with a trailing comment, is a pin. Each case is one frontmatter line in one agents/ file.
def role_pin_line_check(name, line, want):
    """role_has_model_pin gives `want` for an agents/ file whose frontmatter holds the one line `line`."""
    pointer = role_table(name, files={"reviewer.md": "---\nname: reviewer\n%s\n---\n# reviewer\n" % line})
    return role_pin_check(pointer, want, "a reviewer file with the frontmatter line %r" % line)


def role_pin_line_case(name, line, want):
    """The check for one frontmatter line: role_has_model_pin gives `want` for it."""
    def check():
        return role_pin_line_check(name, line, want)
    return check


# ---- H: role_model_rank(model) reads the family a model value holds (decision agent-model-cap, the pin reader's family
# step). A family word is read from the value, never from a trailing comment, so `haiku  # sonnet` holds haiku. The
# control reads bare names only, so a red comment case is the trailing comment alone.
def role_model_rank_check(value, want, what):
    """role_model_rank(value) gives `want`, an index into ROLE_MODEL_RANK."""
    reader = getattr(_load_guard_module(), "role_model_rank", None)
    if reader is None:
        return False, "the guard has no role_model_rank(model) to read a model name's family"
    try:
        got = reader(value)
    except Exception as exc:
        return False, "%s: role_model_rank(%r) raised %r" % (what, value, exc)
    if got != want:
        return False, "%s: role_model_rank(%r) gives %r, want %r" % (what, value, got, want)
    return True, "%s: role_model_rank(%r) gives %r" % (what, value, want)


def role_model_rank_bare_check():
    """Control: a bare model name reads its family. claude-sonnet-5-5 is sonnet (1) and Haiku is haiku (0)."""
    for value, want in (("claude-sonnet-5-5", 1), ("Haiku", 0)):
        ok, detail = role_model_rank_check(value, want, "a bare model name")
        if not ok:
            return ok, detail
    return True, "a bare model name reads its family: claude-sonnet-5-5 is 1, Haiku is 0"


def role_model_rank_comment_check():
    """`haiku  # sonnet is above the row` holds haiku (0). The trailing comment names sonnet, and the reader must not read it."""
    return role_model_rank_check("haiku  # sonnet is above the row", 0, "a trailing comment that names sonnet")


# ---- F: the three role lists agree with the role table (decision agent-model-cap). role_list_drift(pointer_root)
# in hooks/guard.py returns one line per disagreement, and [] when all agree. The lists are constants, and the table
# is read from the pointer at run time. A real role is an agents/ file's `name`, or a built-in name. The junk rows
# below are the ones the reader yields on the real record (fallbackModel, and haiku and opus from the
# measured-cost rows), plus otherSettingKey, a made-up non-role key on opus. None of them is a real role, so none may cause drift.
ROLE_LIST_BUILTINS = ("general-purpose", "claude")
ROLE_LIST_JUNK = ("| `fallbackModel` | sonnet | n/a |\n"
                  "| `otherSettingKey` | opus | n/a |\n"
                  "| `haiku`, `opus` | sonnet | not a role |\n")
DRIFT_ABSENT = "the guard has no role_list_drift(pointer_root) to check the three role lists"


def role_list_table(models=None, rows=""):
    """A decision file with one row per real role at its ROLE_REAL_WANT model. `models` overrides a role's
    model, and `rows` adds rows. The junk rows follow, as on the real record."""
    models = models or {}
    body = "".join("| %s | %s | high |\n" % (role, models.get(role, want)) for role, want in ROLE_REAL_WANT.items())
    return ROLE_TABLE_HEAD + body + rows + ROLE_LIST_JUNK


def role_list_pointer(name, table, extra=()):
    """A pointer checkout for the drift cases: `table`, and an agents/ file for each real role that has no
    built-in name. `extra` names more real roles, each with an agents/ file."""
    agents = [role for role in ROLE_REAL_WANT if role not in ROLE_LIST_BUILTINS] + list(extra)
    return role_table(name, table, agents=agents)


def role_drift_lines(pointer):
    """(lines, why). `lines` is what role_list_drift gives for `pointer`. It is None, with `why` saying
    why, when the guard has no such function, the call raises, or it does not return a list of text."""
    checker = getattr(_load_guard_module(), "role_list_drift", None)
    if checker is None:
        return None, DRIFT_ABSENT
    try:
        lines = checker(pointer)
    except Exception as exc:
        return None, "role_list_drift(pointer_root) raised %r" % (exc,)
    if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
        return None, "role_list_drift(pointer_root) did not return a list of text lines: %r" % (lines,)
    return lines, ""


def role_drift_clean_check(pointer, what):
    """The three lists agree with the table at `pointer`, so there is no drift line."""
    lines, why = role_drift_lines(pointer)
    if lines is None:
        return False, why
    if lines:
        return False, "%d drift lines for %s, want none: %r" % (len(lines), what, lines[:2])
    return True, "%s: the three role lists agree with the table, no drift" % what


def role_drift_names_check(pointer, names, what):
    """The table at `pointer` drifts from the lists, and one drift line names every word in `names`."""
    lines, why = role_drift_lines(pointer)
    if lines is None:
        return False, why
    if not any(all(name in line for name in names) for line in lines):
        return False, "no drift line names %s for %s; got %r" % (" and ".join(names), what, lines[:2])
    return True, "%s: a drift line names %s" % (what, " and ".join(names))


def role_list_real_check():
    return role_drift_clean_check(REPO, "the real decision record")


def role_list_junk_check():
    """The clean table carries the junk rows, and the reader yields them, so the drift check meets them."""
    reader = role_model_reader()
    if reader is None:
        return False, "the guard has no role_model_table(root) to read the decision file"
    pointer = role_list_pointer("listdrift-clean", role_list_table())
    table = reader(pointer) or {}
    absent = [key for key in ("fallbackModel", "otherSettingKey") if key not in table]
    if absent:
        return False, "the reader does not yield %s, so this case proves nothing" % ", ".join(absent)
    return role_drift_clean_check(pointer, "the junk keys fallbackModel and otherSettingKey")


def role_list_haiku_check():
    # The haiku roles are Explore and record-writer (owner, Dec 13 2026). test-author is sonnet now, so the case moves to a
    # role that is still haiku: a record-writer row on sonnet must drift from HAIKU_ROLES.
    pointer = role_list_pointer("listdrift-record-writer", role_list_table({"record-writer": "sonnet"}))
    return role_drift_names_check(pointer, ("record-writer", "HAIKU_ROLES"), "record-writer moved to a sonnet row")


def role_list_opus_check():
    pointer = role_list_pointer("listdrift-scout", role_list_table(rows="| scout | opus | high |\n"), extra=("scout",))
    return role_drift_names_check(pointer, ("scout", "OPUS_STANDING_ROLES"), "a new opus row role")


def role_list_builder_check():
    pointer = role_list_pointer("listdrift-builder", role_list_table({"builder": "opus"}))
    return role_drift_names_check(pointer, ("builder", "OPUS_ROLES"), "builder moved to an opus row")



for _label, pr2015__check in (
    ("role-model: the owner's real decision file reads to the rows the guard enforces", role_real_table_check),
    ("role-model: qualifier rows name no role, and a plain row reads its first Model word", role_rules_check),
    ("role-model: the table is read at each spawn, so an edited row changes the next verdict", role_live_check),
    ("role-model: a missing decision file logs one unread line and allows the spawn", role_unread_missing_check),
    ("role-model: an unreadable decision file logs one unread line and allows the spawn", role_unread_bad_check),
    ("role-model: a pinned agent file sorts before an unreadable one, so the pin reads True", role_pin_first_check),
    ("role-model: an unreadable agent file sorts before a pinned one, so the read gives None", role_pin_unreadable_first_check),
    ("role-list: the three role lists agree with the real decision record", role_list_real_check),
    ("role-list: the junk keys the reader yields on the record cause no drift", role_list_junk_check),
    ("role-list: record-writer moved from a haiku row to sonnet drifts HAIKU_ROLES", role_list_haiku_check),
    ("role-list: a new opus row role drifts OPUS_STANDING_ROLES", role_list_opus_check),
    ("role-list: builder moved to an opus row drifts the override's OPUS_ROLES", role_list_builder_check),
    ("refuter: guard_core names the refuter role in REFUTER_ROLE, the one home the cases read",
     refuter_name_check),
):
    LOG_CHECKS_EXTRA.append((_label, pr2015__check))
    FIXTURELESS_CHECKS.add(pr2015__check)


for _label, _check in (
    ("role-model: the owner's real decision file reads to the rows the guard enforces", role_real_table_check),
    ("role-model: qualifier rows name no role, and a plain row reads its first Model word", role_rules_check),
    ("role-model: a missing decision file logs one unread line and allows the spawn", role_unread_missing_check),
    ("role-model: an unreadable decision file logs one unread line and allows the spawn", role_unread_bad_check),
    ("role-model: a pinned agent file sorts before an unreadable one, so the pin reads True", role_pin_first_check),
    ("role-model: an unreadable agent file sorts before a pinned one, so the read gives None", role_pin_unreadable_first_check),
    ("role-model: a pin of only a comment (`model: # sonnet`) is no pin, so role_has_model_pin is False",
     role_pin_line_case("pinline-comment-only", "model: # sonnet", False)),
    ("role-model: a pin of `model: ~` is no pin, so role_has_model_pin is False",
     role_pin_line_case("pinline-tilde", "model: ~", False)),
    ("role-model: a pin of `model: null` is no pin, so role_has_model_pin is False",
     role_pin_line_case("pinline-null", "model: null", False)),
    ("role-model: a pin of empty quotes (`model: \"\"`) is no pin, so role_has_model_pin is False",
     role_pin_line_case("pinline-empty-quotes", 'model: ""', False)),
    ("role-model: a pin with no value (`model:`) is no pin, so role_has_model_pin is False",
     role_pin_line_case("pinline-empty", "model:", False)),
    ("role-model: a bare pin (`model: sonnet`) is a pin, so role_has_model_pin is True",
     role_pin_line_case("pinline-bare", "model: sonnet", True)),
    ("role-model: a quoted pin with a trailing comment (`model: \"sonnet\" # note`) is a pin, so role_has_model_pin is True",
     role_pin_line_case("pinline-quoted-note", 'model: "sonnet" # note', True)),
    ("role-model: role_model_rank reads a bare model name's family, sonnet 1 and haiku 0", role_model_rank_bare_check),
    ("role-model: role_model_rank does not read sonnet from a trailing comment, so haiku # sonnet is 0",
     role_model_rank_comment_check),
    ("role-list: the three role lists agree with the real decision record", role_list_real_check),
    ("role-list: the junk keys the reader yields on the record cause no drift", role_list_junk_check),
    ("role-list: record-writer moved from a haiku row to sonnet drifts HAIKU_ROLES", role_list_haiku_check),
    ("role-list: a new opus row role drifts OPUS_STANDING_ROLES", role_list_opus_check),
    ("role-list: builder moved to an opus row drifts the override's OPUS_ROLES", role_list_builder_check),
    ("refuter: guard_core names the refuter role in REFUTER_ROLE, the one home the cases read",
     refuter_name_check),
):
    LOG_CHECKS_EXTRA.append((_label, _check))
    FIXTURELESS_CHECKS.add(_check)


# ---- B3: one brief-marker table and one scanner. The table is shared_names.BRIEF_MARKERS, rows of (kind, regex text,
# position). The scanner is guard.marker_hits(brief), a set of (kind, n). Both names are new, so every read happens
# inside its check: a guard without them fails that check with its reason, and the run goes on.
def _marker_hits_fn():
    """guard.marker_hits from the guard under test, or None while the name is absent."""
    return getattr(_load_guard_module(), "marker_hits", None)


def _shared_names_under_test():
    """shared_names.py beside the guard under test, loaded under its own name so no cached copy answers."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "shared_names_under_test", os.path.join(os.path.dirname(GUARD), "shared_names.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def brief_marker_table_check():
    """Each row is (kind, regex text, position). The kinds round, try and audit each have a row, and an audit row holds
    EXPLORE_AUDIT_MARKER, read from the constant."""
    try:
        names = _shared_names_under_test()
    except Exception as exc:
        return False, "shared_names.py does not load: %r" % (exc,)
    rows = getattr(names, "BRIEF_MARKERS", None)
    if rows is None:
        return False, "shared_names has no BRIEF_MARKERS yet"
    if not isinstance(rows, tuple):
        return False, "BRIEF_MARKERS is a %s, want a tuple of rows" % type(rows).__name__
    problems, kinds, audit_texts = [], set(), []
    for row in rows:
        if not (isinstance(row, tuple) and len(row) == 3 and all(isinstance(f, str) for f in row)):
            problems.append("row %r is not (kind, regex text, position) of strings" % (row,))
            continue
        kind, text, position = row
        kinds.add(kind)
        if position not in ("line-start", "first-line"):
            problems.append("%s row has position %r" % (kind, position))
        try:
            re.compile(text)
        except re.error as exc:
            problems.append("%s row does not compile: %s" % (kind, exc))
        if kind == "audit":
            audit_texts.append(text)
    problems += ["no %s row" % kind for kind in ("round", "try", "audit") if kind not in kinds]
    marker = getattr(names, "EXPLORE_AUDIT_MARKER", "")
    if not marker or not any(marker in text for text in audit_texts):
        problems.append("no audit row holds EXPLORE_AUDIT_MARKER")
    if problems:
        return False, "; ".join(problems)
    return True, "BRIEF_MARKERS has round, try and audit rows, each positioned; the audit row holds the constant"


def marker_rows_check(*rows):
    """Each row is (brief, kind, n, holds): marker_hits(brief) holds (kind, n) when holds is True, and lacks it when
    False. The note names each row that is wrong."""
    def check():
        marker_hits = _marker_hits_fn()
        if marker_hits is None:
            return False, "guard.py has no marker_hits(brief) yet"
        wrong = []
        for brief, kind, n, holds in rows:
            try:
                got = marker_hits(brief)
            except Exception as exc:
                return False, "marker_hits(%r) raised %r" % (brief, exc)
            if not isinstance(got, set):
                return False, "marker_hits(%r) returned a %s, want a set" % (brief, type(got).__name__)
            if ((kind, n) in got) != holds:
                wrong.append("marker_hits(%r) %s (%s, %r)" % (brief, "lacks" if holds else "holds", kind, n))
        if wrong:
            return False, "; ".join(wrong)
        return True, "%d marker_hits rows as ruled" % len(rows)
    return check


def marker_none_check():
    marker_hits = _marker_hits_fn()
    if marker_hits is None:
        return False, "guard.py has no marker_hits(brief) yet"
    try:
        got = marker_hits(None)
    except Exception as exc:
        return False, "marker_hits(None) raised %r" % (exc,)
    if not isinstance(got, set) or got:
        return False, "marker_hits(None) is %r, want an empty set" % (got,)
    return True, "marker_hits(None) is an empty set"


def brief_markers_order_check():
    """brief_markers(brief) keeps the markers in the order the brief lists them. step_up_reason acts on the first
    one it meets, so that order picks the refusal text a reviewer on haiku gets. The brief lists the later-numbered
    marker first; a reversed scan would give the reviewer the other refusal."""
    guard = _load_guard_module()
    brief_markers = getattr(guard, "brief_markers", None)
    step_up_reason = getattr(guard, "step_up_reason", None)
    if brief_markers is None or step_up_reason is None:
        return False, "guard.py has no brief_markers(brief) or step_up_reason(prompt, role, model) yet"
    brief = "Round 3 of 3\nRound 2 of 3"
    try:
        got = [(kind.lower(), n) for kind, n in brief_markers(brief)]
        reason = step_up_reason(brief, "reviewer", "haiku")
    except Exception as exc:
        return False, "brief_markers or step_up_reason raised %r" % (exc,)
    wrong = []
    if got != [("round", "3"), ("round", "2")]:
        wrong.append("brief_markers gives %r, want the Round 3 marker then the Round 2 one" % (got,))
    if not reason.startswith("Reviewer round 3 runs on Sonnet."):
        wrong.append("a reviewer on haiku gets %r, want the Round 3 refusal" % (reason,))
    if "Sonnet or Opus" in reason:
        wrong.append("a reviewer's round 3 remedy names Opus, want Sonnet only: %r" % (reason,))
    if wrong:
        return False, "; ".join(wrong)
    return True, "brief_markers keeps line order; a reviewer on haiku gets the Round 3 refusal"


FENCE = "`" * 3  # built from parts, so this file opens no fence of its own


_BRIEF_MARKER_CHECKS = (
    ("brief markers: BRIEF_MARKERS has round, try and audit rows, each positioned, and the audit row holds "
     "EXPLORE_AUDIT_MARKER", brief_marker_table_check),
    ("brief markers: a Round line on line two counts as round 2",
     marker_rows_check(("Find X.\nRound 2 of 3", "round", "2", True))),
    ("brief markers: Audit: on the first line counts as audit, with no n",
     marker_rows_check(("Audit: check", "audit", None, True))),
    ("brief markers: Audit: on line two does not count as audit",
     marker_rows_check(("Find X.\nAudit: y", "audit", None, False))),
    ("brief markers: Audit: after prose on the first line counts as audit",
     marker_rows_check(("Please read the Audit: docs", "audit", None, True))),
    ("brief markers: a lowercase audit: does not count as audit (case-sensitive)",
     marker_rows_check(("audit: x", "audit", None, False))),
    ("brief markers: marker_hits(None) is an empty set", marker_none_check),
    ("brief markers: a lone quote in the prose ahead does not hide a Round line on line two",
     marker_rows_check(("Don't skip the check.\nRound 2 of 3.", "round", "2", True))),
    ("brief markers: a markdown heading or a // line ahead does not hide a Round line on line two",
     marker_rows_check(("## Lane c204\nRound 2 of 3.", "round", "2", True),
                       ("// lane c204\nRound 2 of 3.", "round", "2", True))),
    ("brief markers: a backtick span open across lines does not hide a Round line that starts a line",
     marker_rows_check(("Check `a\nRound 2 of 3` now.", "round", "2", True))),
    ("brief markers: first-line Round counts with a role word ahead, first-line Try does not, "
     "a Try line at line start counts",
     marker_rows_check(("Builder, Round 3 of 3. Fix.", "round", "3", True),
                       ("Builder, Try 3 of 3. Fix.", "try", "3", False),
                       ("Find X.\nTry 3 of 3.", "try", "3", True))),
    ("brief markers: a first line that starts with a marker in any case keeps the first-line rule off",
     marker_rows_check(("ROUND 1 OF 3 then Round 2 of 3", "round", "2", False),
                       ("Round 2 Of 3 and Round 3 of 3", "round", "3", False))),
    ("brief markers: brief_markers keeps line order, and a reviewer on haiku gets the Round 3 refusal from it",
     brief_markers_order_check),
    ("brief markers: fence: a Round or Try line inside a closed ``` fence does not count",
     marker_rows_check(("Find X.\n" + FENCE + "\nRound 3 of 3\n" + FENCE, "round", "3", False),
                       ("Find X.\n" + FENCE + "\nTry 3 of 3\n" + FENCE, "try", "3", False),
                       ("Find X.\n  " + FENCE + "text\nRound 3 of 3\n  " + FENCE, "round", "3", False))),
    ("brief markers: fence: a Round line outside a fence still counts",
     marker_rows_check((FENCE + "\nquoted\n" + FENCE + "\nRound 3 of 3", "round", "3", True),
                       ("Run " + FENCE + "x" + FENCE + " now.\nRound 2 of 3", "round", "2", True),
                       (FENCE + "git status" + FENCE + " first.\nRound 2 of 3", "round", "2", True))),
    ("brief markers: fence: an unclosed or odd fence hides no Round line",
     marker_rows_check(("Find X.\n" + FENCE + "\nRound 3 of 3", "round", "3", True),
                       (FENCE + "\nquoted\n" + FENCE + "\n" + FENCE + "\nRound 3 of 3", "round", "3", True),
                       ("Stray:\n" + FENCE + "\nRound 2 of 3\n" + FENCE + "\nquoted\n" + FENCE,
                        "round", "2", True))),
)
for _label, _check in _BRIEF_MARKER_CHECKS:
    LOG_CHECKS_EXTRA.append((_label, _check))
    FIXTURELESS_CHECKS.add(_check)

# The verdict reads the same scan: a reviewer whose brief only quotes a fourth round is not refused for one.
add("brief markers: fence: a sonnet reviewer with a fenced Round 4 of 3 quote is allowed",
    "allow", tool="Agent", config=ROLE_REAL_CFG,
    **role_input("reviewer", "sonnet", "Review the diff.\n" + FENCE + "\nRound 4 of 3\n" + FENCE))


# ---- B4: the fix verifier marker (owner item 444 a). A reviewer's fix verifier carries no round, so it
# lifts to Sonnet on FIX_CHECK_MARKER. The marker counts only when the brief's first non-blank line starts with it, leading
# spaces and tabs aside, and it is case-sensitive: text ahead of it on that line does not count. It lifts a reviewer on
# Sonnet only: Haiku passes on its own row, Opus stays under the ceiling, and a builder, a test-author or an Explore gets no
# lift. The constant is read from shared_names at module load, never copied. A missing constant reads as FIX_UNBUILT, so
# each case fails on its assert, not on an import error.
FIX_UNBUILT = "FIX_CHECK_NOT_BUILT"
try:
    FIX_MARKER = getattr(_shared_names_under_test(), "FIX_CHECK_MARKER", FIX_UNBUILT)
except Exception:
    FIX_MARKER = FIX_UNBUILT
FIX_MARKER_LOWER = FIX_MARKER.lower()


def fix_check_row_check():
    """BRIEF_MARKERS has a fixcheck row on the first line, and that row reads FIX_CHECK_MARKER."""
    try:
        names = _shared_names_under_test()
    except Exception as exc:
        return False, "shared_names.py does not load: %r" % (exc,)
    marker = getattr(names, "FIX_CHECK_MARKER", None)
    if not isinstance(marker, str) or not marker:
        return False, "shared_names has no FIX_CHECK_MARKER yet"
    rows = [row for row in getattr(names, "BRIEF_MARKERS", ())
            if isinstance(row, tuple) and len(row) == 3 and row[0] == "fixcheck"]
    if not rows:
        return False, "BRIEF_MARKERS has no fixcheck row yet"
    problems = []
    if not any(row[2] == "first-line" for row in rows):
        problems.append("the fixcheck row is not first-line")
    try:
        reads_marker = any(re.search(row[1], marker) for row in rows)
    except re.error as exc:
        return False, "the fixcheck row does not compile: %s" % (exc,)
    if not reads_marker:
        problems.append("no fixcheck row reads FIX_CHECK_MARKER")
    if problems:
        return False, "; ".join(problems)
    return True, "BRIEF_MARKERS has a first-line fixcheck row that reads FIX_CHECK_MARKER"


_FIX_CHECK_CHECKS = (
    ("brief markers: BRIEF_MARKERS has a first-line fixcheck row that reads FIX_CHECK_MARKER", fix_check_row_check),
    ("brief markers: the fix verifier marker on the first line counts as fixcheck, with no n",
     marker_rows_check((FIX_MARKER + ". Re-run the cases.", "fixcheck", None, True))),
    ("brief markers: the fix verifier marker after prose on the first line does not count as fixcheck",
     marker_rows_check(("Reviewer, " + FIX_MARKER + ". Re-run the cases.", "fixcheck", None, False))),
    ("brief markers: the fix verifier marker after markup on the first line does not count as fixcheck",
     marker_rows_check(("**" + FIX_MARKER + ":** re-run the cases.", "fixcheck", None, False))),
    ("brief markers: the fix verifier marker on the first non-blank line after blank lines counts as fixcheck",
     marker_rows_check(("\n\n" + FIX_MARKER + ". Re-run the cases.", "fixcheck", None, True))),
    ("brief markers: the fix verifier marker on line two does not count as fixcheck",
     marker_rows_check(("Find X.\n" + FIX_MARKER + ". Re-run the cases.", "fixcheck", None, False))),
    ("brief markers: a lowercase fix verifier marker on the first line does not count as fixcheck (case-sensitive)",
     marker_rows_check((FIX_MARKER_LOWER + ". Re-run the cases.", "fixcheck", None, False))),
)
for _label, _check in _FIX_CHECK_CHECKS:
    LOG_CHECKS_EXTRA.append((_label, _check))
    FIXTURELESS_CHECKS.add(_check)

# A reviewer on Sonnet with the marker on its first line passes. A reviewer's refusal names the marker in its remedy; a
# test-author's and an Explore's refusals never name it.
role_model_allow("role-model: fix verifier: reviewer on sonnet with the marker on line one is allowed", "reviewer", "sonnet",
                 FIX_MARKER + ". Re-run the cases.")
role_model_allow("role-model: fix verifier: reviewer on sonnet with a role word ahead of the marker on line one is allowed (its row)",
                 "reviewer", "sonnet", "Reviewer, " + FIX_MARKER + ". Re-run the cases.")
role_model_allow("role-model: fix verifier: reviewer on sonnet with markup ahead of the marker on line one is allowed (its row)",
                 "reviewer", "sonnet", "**" + FIX_MARKER + ":** re-run the cases.")
role_model_allow("role-model: fix verifier: reviewer on sonnet with the marker first on line one and a Round 1 of 3 after it is "
                 "allowed", "reviewer", "sonnet", FIX_MARKER + ". Round 1 of 3 finding F1, head abc1234.")
role_model_allow("role-model: fix verifier: reviewer on sonnet with the marker after leading spaces on line one is allowed",
                 "reviewer", "sonnet", "   " + FIX_MARKER + ", PR 7")
role_model_allow("role-model: fix verifier: reviewer on sonnet with the marker after a leading tab on line one is allowed",
                 "reviewer", "sonnet", "\t" + FIX_MARKER + ", PR 7")
role_model_allow("role-model: fix verifier: reviewer on sonnet with Round 1 of 3 first on line one and the marker after it is allowed (its row)",
                 "reviewer", "sonnet", "Round 1 of 3. New lane after " + FIX_MARKER + " FAIL on PR 12. Review it.")
role_model_allow("role-model: fix verifier: reviewer on sonnet with Re: ahead of the marker on line one is allowed (its row)",
                 "reviewer", "sonnet", "Re: " + FIX_MARKER + " of PR 7")
# The row ends on \b, so a longer word that starts with the marker does not lift a reviewer on Sonnet.
role_model_allow("role-model: fix verifier: reviewer on sonnet with Fix checkpoint on line one is allowed (its row)",
                 "reviewer", "sonnet", FIX_MARKER + "point for PR 2296")
role_model_allow("role-model: fix verifier: reviewer on sonnet with the marker after blank lines, as its first non-blank "
                 "line, is allowed", "reviewer", "sonnet", "\n\n" + FIX_MARKER + ". Re-run the cases.")
role_model_allow("role-model: fix verifier: the same reviewer spawn as a Task on sonnet is allowed", "reviewer", "sonnet",
                 FIX_MARKER + ". Re-run the cases.", tool="Task")
workflow_allow("role-model: fix verifier: Workflow reviewer on sonnet with the marker on line one is allowed",
               _step_flow("'%s. Re-run the cases.'" % FIX_MARKER, "agentType: 'reviewer', model: 'sonnet'"))
# A fix verifier runs Sonnet, set per spawn, so Haiku is refused. The Sonnet floor judges it before the role row, and its
# refusal names Sonnet and not Opus.
add("role-model: fix verifier: reviewer on haiku with the marker is floor-denied, names Sonnet and not Opus",
    "deny", "agent-model-floor", tool="Agent", config=ROLE_REAL_CFG, carries=("Sonnet is the floor for this role",),
    lacks=("Opus",),
    **role_input("reviewer", "haiku", FIX_MARKER + ". Re-run the cases."))
role_model_allow("role-model: fix verifier: reviewer on sonnet with no marker is allowed (its row is sonnet)",
                 "reviewer", "sonnet", "Check the diff for typos.")
role_model_allow("role-model: fix verifier: the marker on line two does not matter to a reviewer on sonnet (its row)",
                 "reviewer", "sonnet", "Check the diff.\n" + FIX_MARKER + ". Re-run the cases.")
role_model_allow("role-model: fix verifier: a lowercase marker on line one does not matter to a reviewer on sonnet (its row)",
                 "reviewer", "sonnet", FIX_MARKER_LOWER + ". Re-run the cases.")
# The lift reaches only a model below the top rank. A model the table does not rank counts above it, so the marker does not
# lift a reviewer on it. The refusal is the role row's, under agent-role-model.
role_model_refuse("role-model: fix verifier: reviewer on claude-mystery-9 with the marker on line one is denied under "
                  "agent-role-model, the lift does not reach an unranked model", "reviewer", "claude-mystery-9",
                 FIX_MARKER + ". Re-run the cases.")
role_opus_refuse("role-model: fix verifier: reviewer on opus with the marker is denied under agent-model-cap, the ceiling holds",
                 "reviewer", "opus", FIX_MARKER + ". Re-run the cases.")
role_opus_refuse("role-model: fix verifier: builder on opus with the marker is denied under agent-model-cap, no lift",
                 "builder", "opus", FIX_MARKER + ". Fix the failing case.")
role_floor_refuse("role-model: fix verifier: test-author on haiku with the marker is floor-denied, and names no fix verifier marker",
                  "test-author", "haiku", FIX_MARKER + ". Write the failing cases.",
                  carries=("Sonnet is the floor for this role",),
                  lacks=(ROUND_MARKER, FIX_MARKER) + FREE_ROUND_MARKERS)
role_model_refuse("role-model: fix verifier marker: Explore on sonnet with the marker is denied, only the audit marker lifts an Explore",
                  "Explore", "sonnet", FIX_MARKER + ". Find where X is defined.", carries=(EXPLORE_MARKER,),
                  lacks=ROLE_LACKS + (FIX_MARKER,))

# A reviewer's refusal names each brief form that lifts it above its row: rounds 2 and 3, and the fix verifier on line one.
# It also says the first round and the test-author run on their role's model. A builder's refusal names none of these.
role_floor_refuse("role-model: reviewer on haiku with no round line is floor-denied, and names no round form or round 1 sentence",
                  "reviewer", "haiku", "Check the diff for typos.", carries=("Sonnet is the floor for this role",),
                  lacks=(ROUND_MARKER, ROUND_ONE_SENTENCE, ROUND_FIX_FORM) + FREE_ROUND_MARKERS)
role_opus_refuse("role-model: builder on fable is denied under agent-model-cap and names no reviewer form or round 1 sentence",
                 "builder", "fable", "Fix the failing case.",
                 lacks=ROLE_LACKS + (ROUND_MARKER, FIX_MARKER, ROUND_FIX_FORM, ROUND_ONE_SENTENCE) + FREE_ROUND_MARKERS)
# A reviewer on a model the table does not rank, with no round line, and no free round left to name: the refusal's remedy holds
# no round blanks, so its text has no empty `()` and no `N = ` (a typo'd model word gets the same remedy, with no family).
role_model_refuse("role-model: reviewer on an unranked model with no round line is denied, with no empty round blanks in its remedy",
                  "reviewer", "mystery-model-7", "Check the diff for typos.", lacks=ROLE_LACKS + ROLE_NAMING + ("()", "N = "))
# A fix verifier on a later round lifts a reviewer on Sonnet when its first line is the round marker and the words `(fix check)`.
# The round row reads that line, so the lift comes from the row, not from the fix verifier marker.
role_model_allow("role-model: round row: reviewer on sonnet with Round 2 of 3 (fix check) on line one is allowed, as a round 2 brief",
                 "reviewer", "sonnet", "Round 2 of 3 (fix check). Re-run the cases.")
# The first-round sentence and the fix verifier round form stay out of an Explore's and a test-author's refusal.
role_model_refuse("role-model: Explore on sonnet names neither the round 1 sentence nor the fix verifier round form",
                  "Explore", "sonnet", "Find where X is defined.", carries=(EXPLORE_MARKER,),
                  lacks=ROLE_LACKS + (ROUND_ONE_SENTENCE, ROUND_FIX_FORM))
role_floor_refuse("role-model: test-author on haiku names neither the round 1 sentence nor the fix verifier round form",
                  "test-author", "haiku", "Write the failing cases.", carries=("Sonnet is the floor for this role",),
                  lacks=(ROUND_ONE_SENTENCE, ROUND_FIX_FORM))

def flipped_guard_path(name, old, new):
    """The guard, with one line of it replaced, run from a tree of its own: hooks/ holds every guard module, and
    lint/ sits beside it, since the guard reads lint/layout.py from ../lint (without it the role table reads as
    unread and every role-model arm passes). A line that is not found once, or is found twice, leaves the tree
    unedited, so the case that names it fails on its first carry."""
    root = os.path.join(ROOT, "flipped", name)
    tree = os.path.join(root, "hooks")
    mutate_shared.guard_tree(tree)
    shutil.copytree(os.path.join(HERE, "..", "lint"), os.path.join(root, "lint"),
                    ignore=shutil.ignore_patterns("__pycache__"))
    try:
        mutate_shared.apply_mutant(tree, old, new)
    except (mutate_shared.StaleMutant, mutate_shared.AmbiguousMutant):
        pass
    return os.path.join(tree, "guard.py")


# The first round is free: the copied guard's free-rounds constant reads every round, so the refusal names it among them.
# Its sentence then says the test-author runs on its role's model, and does not say the first round runs on its row.
FLIPPED_GUARD = flipped_guard_path("round-one-free", 'ROLE_REVIEWER_FREE_ROUNDS = ("2", "3")',
                                   'ROLE_REVIEWER_FREE_ROUNDS = ("1", "2", "3")')


# ---- I: the reviewer's first-round row. A brief with no `Round N of 3` line is first round, and it takes the record's one `1` row
# (decision agent-model-cap, the round rows). A `Guard or check:` line in the brief lifts no row and changes no verdict. The
# `1` row is sonnet in this fixture, so these cases read the row whatever the live record holds. Section K reads the live record.
ROUND_TABLE_HEAD = "| Role | Round | Model | Effort |\n|---|---|---|---|\n"
ROLE_GUARD_SONNET_CFG = role_config("guardsonnet", role_table(
    "guardsonnet", ROLE_TABLE_RULES + "\n" + ROUND_TABLE_HEAD + "| reviewer | 1 guard | sonnet | xhigh |\n"))


def guard_row_allow(name, role, model, prompt, tool="Agent", env=None):
    """role_model_allow on the sonnet `1 guard` fixture."""
    role_model_allow(name, role, model, prompt, tool=tool, config=ROLE_GUARD_SONNET_CFG, env=env)


def guard_row_refuse(name, role, model, prompt, tool="Agent", carries=(ROLE_REMEDY,), lacks=ROLE_LACKS, env=None):
    """role_model_refuse on the sonnet `1 guard` fixture."""
    role_model_refuse(name, role, model, prompt, tool=tool, config=ROLE_GUARD_SONNET_CFG, carries=carries, lacks=lacks,
                      env=env)


def workflow_guard_row_allow(name, script):
    """workflow_allow on the sonnet `1 guard` fixture."""
    add(name, "allow", tool="Workflow", config=ROLE_GUARD_SONNET_CFG, script=script)


def workflow_guard_row_refuse(name, script, rule="agent-model-cap", carries=(), lacks=()):
    """workflow_refuse on the sonnet `1 guard` fixture."""
    add(name, "deny", rule, tool="Workflow", config=ROLE_GUARD_SONNET_CFG, carries=carries, lacks=lacks, script=script)


REVIEW_GUARD_MARKER = "Guard or check: yes"  # the review record's line; see the header above
GUARD_NO_LINE = "Guard or check: no"


# A reviewer on Sonnet passes with the marker at a line start: on line 1 or later, on any round, with text after it on
# its line, and as a whole brief. A Haiku reviewer with the marker is refused at the step-up, below.
guard_row_allow("role-model: reviewer on sonnet with the guard marker on line 1 is allowed", "reviewer", "sonnet",
                 REVIEW_GUARD_MARKER + "\nCheck the guard diff.")
guard_row_allow("role-model: reviewer on sonnet with the guard marker on line 3 is allowed", "reviewer", "sonnet",
                 "Check the diff.\nThe lane is c204.\n" + REVIEW_GUARD_MARKER)
guard_row_allow("role-model: reviewer on sonnet on Round 1 with the guard marker is allowed (round 1 runs on Sonnet "
                 "for a guard diff)", "reviewer", "sonnet", "Round 1 of 3. Check the guard diff.\n" + REVIEW_GUARD_MARKER)
guard_row_allow("role-model: reviewer on sonnet with text after the guard marker on its line is allowed (it starts "
                 "with the marker)", "reviewer", "sonnet", REVIEW_GUARD_MARKER + ". The diff edits the guard.")
guard_row_allow("role-model: reviewer on sonnet whose whole brief is the guard marker is allowed", "reviewer", "sonnet",
                 REVIEW_GUARD_MARKER)
guard_row_allow("role-model: reviewer on sonnet with the guard marker at the end of a 400-line brief is allowed",
                 "reviewer", "sonnet", "Check the diff.\n" * 399 + REVIEW_GUARD_MARKER)
guard_row_allow("role-model: reviewer on sonnet as a Task with the guard marker is allowed", "reviewer", "sonnet",
                 REVIEW_GUARD_MARKER + "\nCheck the guard diff.", tool="Task")
# A guard-marked first-round reviewer below its `1 guard` row (sonnet) is refused at the step-up. The reason is a literal
# here, never read from the guard, and it names the row's model.
add("role-model: reviewer on haiku with the guard marker is floor-denied (the Sonnet floor, before the step-up)",
    "deny", "agent-model-floor", tool="Agent", config=ROLE_GUARD_SONNET_CFG,
    carries=("Sonnet is the floor for this role",),
    **role_input("reviewer", "haiku", REVIEW_GUARD_MARKER + "\nCheck the guard diff."))
# The reviewer's row and its guard row are both sonnet, so a blank or missing model on a guard-marked reviewer runs
# sonnet and passes. The guard marker lifts nothing a sonnet reviewer can reach.
add("role-model: round 1 reviewer with the guard marker and a blank model is allowed (its row and guard row are sonnet)",
    "allow", config=ROLE_GUARD_SONNET_CFG, tool="Agent", env=UNSET_DEFAULT,
    **role_input("reviewer", "  ", REVIEW_GUARD_MARKER + "\nCheck the guard diff."))
add("role-model: round 1 reviewer with the guard marker and no model field is allowed (its row and guard row are sonnet)",
    "allow", config=ROLE_GUARD_SONNET_CFG, tool="Agent", env=UNSET_DEFAULT,
    **role_input("reviewer", None, REVIEW_GUARD_MARKER + "\nCheck the guard diff."))
# A marker line may start with leading blanks: the brief table's line-start rows allow them, and a brief indents its
# template line. The brief with no round line is the case, since only the marker lifts Sonnet there.
guard_row_allow("role-model: reviewer on sonnet on Round 1 with the guard marker after two spaces is allowed", "reviewer",
                 "sonnet", "Round 1 of 3. Check the guard diff.\n  " + REVIEW_GUARD_MARKER)
guard_row_allow("role-model: reviewer on sonnet on Round 1 with the guard marker after four spaces is allowed", "reviewer",
                 "sonnet", "Round 1 of 3. Check the guard diff.\n    " + REVIEW_GUARD_MARKER)
guard_row_allow("role-model: reviewer on sonnet on Round 1 with the guard marker after a tab is allowed", "reviewer",
                 "sonnet", "Round 1 of 3. Check the guard diff.\n\t" + REVIEW_GUARD_MARKER)

# Owner, Dec 13 2026: a sonnet reviewer is at its row, so the marker's form no longer decides its verdict. These pins hold
# that each form of the marker, and each near miss, is allowed on sonnet. A form that is not a marker reads no value.
guard_row_allow("role-model: reviewer on sonnet with Guard or check: no is allowed (its row is sonnet)", "reviewer", "sonnet",
                 "Check the docs diff.\n" + GUARD_NO_LINE)
guard_row_allow("role-model: reviewer on sonnet with the guard marker mid-line is allowed (its row is sonnet)", "reviewer",
                 "sonnet", "Check the diff. " + REVIEW_GUARD_MARKER)
# A model the table does not rank sits above every row, so the marker lifts it no more than a Round N line does.
guard_row_refuse("role-model: reviewer on an unranked model with the guard marker is denied (claude-mystery-9 is above "
                  "the row)", "reviewer", "claude-mystery-9", REVIEW_GUARD_MARKER + "\nCheck the guard diff.")
# A fenced block is quoted text, as cite-by-id reads it, so a marker line inside one is no marker. A fence that closes
# before the marker line leaves the marker a line of the brief, so it counts.
guard_row_allow("role-model: reviewer on sonnet whose only guard marker line sits inside a ``` fence is allowed (its row is sonnet)",
                 "reviewer", "sonnet", "Check the docs diff.\n" + MD_FENCE + "\n" + REVIEW_GUARD_MARKER + "\n" + MD_FENCE)
guard_row_allow("role-model: reviewer on sonnet whose guard marker follows a closed ``` fence is allowed", "reviewer",
                 "sonnet", "Check the guard diff.\n" + MD_FENCE + "\nsome code\n" + MD_FENCE + "\n" + REVIEW_GUARD_MARKER)
guard_row_allow("role-model: reviewer on sonnet with the guard marker in lowercase is allowed (its row is sonnet)",
                 "reviewer", "sonnet", REVIEW_GUARD_MARKER.lower())
# A `|`, a `-` or a letter after yes (the template line `Guard or check: yes|no`, `yesterday`, `yes-ish`) is not the value yes.
guard_row_allow("role-model: reviewer on sonnet with the template line Guard or check: yes|no is allowed (its row is sonnet)",
                 "reviewer", "sonnet", "Check the docs diff.\nGuard or check: yes|no")
guard_row_allow("role-model: reviewer on sonnet with Guard or check: yesterday is allowed (its row is sonnet)",
                 "reviewer", "sonnet", "Check the docs diff.\nGuard or check: yesterday")
guard_row_allow("role-model: reviewer on sonnet with Guard or check: yes alone on its line is allowed",
                 "reviewer", "sonnet", "Check the guard diff.\n" + REVIEW_GUARD_MARKER)
guard_row_allow("role-model: reviewer on sonnet with Guard or check: yes and a trailing space is allowed",
                 "reviewer", "sonnet", "Check the guard diff.\n" + REVIEW_GUARD_MARKER + " \nThe lane is c204.")
guard_row_allow("role-model: reviewer on sonnet with Guard or check: yes then a parenthesis is allowed",
                 "reviewer", "sonnet", "Check the guard diff.\n" + REVIEW_GUARD_MARKER + " (`hooks/`)")
guard_row_allow("role-model: reviewer on sonnet with Guard or check: yes then a full stop is allowed",
                 "reviewer", "sonnet", "Check the guard diff.\n" + REVIEW_GUARD_MARKER + ".")
guard_row_allow("role-model: reviewer on sonnet with Guard or check: yes then a tab and text is allowed",
                 "reviewer", "sonnet", "Check the guard diff.\n" + REVIEW_GUARD_MARKER + "\tThe diff edits the guard.")
# A CRLF brief ends every line `\r\n`, so its marker line ends `yes\r`. The CR after yes is a line end, not text after it.
guard_row_allow("role-model: reviewer on sonnet with a CRLF brief whose Guard or check: yes line ends CR is allowed",
                 "reviewer", "sonnet", "Check the guard diff.\r\n" + REVIEW_GUARD_MARKER + "\r\nThe lane is c204.\r\n")
guard_row_allow("role-model: reviewer on sonnet with the indented template line Guard or check: yes|no is allowed (its row is sonnet)",
                 "reviewer", "sonnet", "Check the docs diff.\n    Guard or check: yes|no")
guard_row_allow("role-model: reviewer on sonnet with a bulleted Guard or check: yes is allowed (its row is sonnet)", "reviewer",
                 "sonnet", "Check the docs diff.\n- " + REVIEW_GUARD_MARKER)
# Opus stays refused under agent-model-cap, marker or not.
role_opus_refuse("role-model: reviewer on opus with the guard marker is denied under agent-model-cap", "reviewer", "opus",
                 REVIEW_GUARD_MARKER + "\nCheck the guard diff.")
# The marker reads for a reviewer only. A test-author on its sonnet row is allowed with the marker, and no refusal names it.
role_model_allow("role-model: test-author on sonnet with the guard marker is allowed (its row is sonnet, the marker is not read)",
                 "test-author", "sonnet", "Write the failing cases.\n" + REVIEW_GUARD_MARKER)
role_model_refuse("role-model: Explore on sonnet with the guard marker and no Audit: is denied, and names no guard marker",
                  "Explore", "sonnet", "Find where X is defined.\n" + REVIEW_GUARD_MARKER,
                  carries=(EXPLORE_MARKER,), lacks=ROLE_LACKS + (REVIEW_GUARD_MARKER,))

# A Workflow agent() call faces the same reading: a reviewer on Sonnet with the marker at a line start passes, and the
# marker mid-line, a `no` value, or Opus does not.
workflow_guard_row_allow("role-model: Workflow reviewer on sonnet with the guard marker on line 1 is allowed",
               _step_flow("'%s. Check the guard diff.'" % REVIEW_GUARD_MARKER, "agentType: 'reviewer', model: 'sonnet'"))
workflow_guard_row_allow("role-model: Workflow reviewer on sonnet with the guard marker mid-line is allowed (its row is sonnet)",
                _step_flow("'Check the guard diff. %s'" % REVIEW_GUARD_MARKER, "agentType: 'reviewer', model: 'sonnet'"))
workflow_guard_row_allow("role-model: Workflow reviewer on sonnet with Guard or check: no is allowed (its row is sonnet)",
                _step_flow("'%s. Check the docs.'" % GUARD_NO_LINE, "agentType: 'reviewer', model: 'sonnet'"))
workflow_refuse("role-model: Workflow reviewer on opus with the guard marker is denied under agent-model-cap",
                _step_flow("'%s. Check the guard diff.'" % REVIEW_GUARD_MARKER, "agentType: 'reviewer', model: 'opus'"))

ROLE_ONE_SONNET_CFG = role_config("onesonnet", role_table(
    "onesonnet", ROLE_TABLE_RULES + "\n" + ROUND_TABLE_HEAD + "| reviewer | 1 | sonnet | xhigh |\n"))
GUARD_LINE_YES = "Guard or check: yes"  # a literal brief line: the guard reads no such line as a lift, or as a remedy
GUARD_LINE_NO = "Guard or check: no"
GUARD_STEP_UP_SONNET = "Reviewer round 1 runs on Sonnet."


def one_row_allow(name, role, model, prompt, tool="Agent", env=None):
    """role_model_allow on the sonnet `1` row fixture."""
    role_model_allow(name, role, model, prompt, tool=tool, config=ROLE_ONE_SONNET_CFG, env=env)


def workflow_one_row_allow(name, script):
    """workflow_allow on the sonnet `1` row fixture."""
    add(name, "allow", tool="Workflow", config=ROLE_ONE_SONNET_CFG, script=script)


# A first-round reviewer on Sonnet is allowed by the sonnet `1` row, with or without a round line, and whatever its guard line says.
one_row_allow("role-model: reviewer on sonnet with no round line is allowed on the sonnet round 1 row",
              "reviewer", "sonnet", "Check the diff for typos.")
one_row_allow("role-model: reviewer on sonnet on Round 1 of 3 is allowed on the sonnet round 1 row",
              "reviewer", "sonnet", "Round 1 of 3. Check the diff for typos.")
one_row_allow("role-model: reviewer on sonnet with a guard or check yes line is allowed, the line lifts nothing and changes no row",
              "reviewer", "sonnet", "Check the guard diff.\n" + GUARD_LINE_YES)
one_row_allow("role-model: reviewer on sonnet with a guard or check no line is allowed, the line changes no row",
              "reviewer", "sonnet", "Check the docs diff.\n" + GUARD_LINE_NO)
one_row_allow("role-model: reviewer on sonnet whose whole brief is a guard or check yes line is allowed on the round 1 row",
              "reviewer", "sonnet", GUARD_LINE_YES)
one_row_allow("role-model: reviewer on sonnet as a Task on round 1 is allowed on the sonnet round 1 row",
              "reviewer", "sonnet", "Check the diff.", tool="Task")
# The second round and the fix verifier keep their sonnet rows, whatever the guard line says.
role_model_allow("role-model: round 2 reviewer on sonnet is allowed (round 2 keeps its sonnet row)",
                 "reviewer", "sonnet", "Round 2 of 3. Check the guard diff.\n" + GUARD_LINE_YES)
role_model_allow("role-model: fix verifier: reviewer on sonnet is allowed (the fix verifier row is sonnet)",
                 "reviewer", "sonnet", "Fix check. Confirm the fix to the named finding.\n" + GUARD_LINE_YES)
# A Haiku reviewer on the first round is refused at the step-up, whatever its guard line says. The Opus spawn is refused under agent-model-cap.
add("role-model: reviewer on haiku on round 1 is denied at the Sonnet floor (its 1 row is sonnet)",
    "deny", "agent-model-floor", tool="Agent", config=ROLE_ONE_SONNET_CFG, carries=("Sonnet is the floor for this role.",), lacks=("Spawn it with model",),
    **role_input("reviewer", "haiku", "Check the diff for typos.\n" + GUARD_LINE_YES))
add("role-model: round 1 reviewer with a blank model is allowed on the sonnet round 1 row, the fill gives it sonnet",
    "allow", tool="Agent", config=ROLE_ONE_SONNET_CFG, env=UNSET_DEFAULT,
    **role_input("reviewer", "  ", "Check the diff for typos."))
add("role-model: round 1 reviewer with no model field is allowed on the sonnet round 1 row, the fill gives it sonnet",
    "allow", tool="Agent", config=ROLE_ONE_SONNET_CFG, env=UNSET_DEFAULT,
    **role_input("reviewer", None, "Check the diff for typos."))
role_opus_refuse("role-model: reviewer on opus with a guard or check yes line is denied under agent-model-cap", "reviewer", "opus",
                 "Check the guard diff.\n" + GUARD_LINE_YES)
# The lift is the reviewer's row alone. Other roles stay refused, and their refusals name no guard line.
role_model_allow("role-model: test-author on sonnet with a guard or check yes line is allowed, the line lifts nothing and changes no row",
                 "test-author", "sonnet", "Write the failing cases.\n" + GUARD_LINE_YES)
role_model_refuse("role-model: Explore on sonnet with a guard or check yes line and no Audit: is denied, and names no guard line",
                  "Explore", "sonnet", "Find where X is defined.\n" + GUARD_LINE_YES,
                  carries=(EXPLORE_MARKER,), lacks=ROLE_LACKS + (GUARD_LINE_YES,))
workflow_one_row_allow("role-model: Workflow reviewer on sonnet on round 1 is allowed on the sonnet round 1 row",
                       _step_flow("'Check the guard diff.'", "agentType: 'reviewer', model: 'sonnet'"))
workflow_refuse("role-model: Workflow reviewer on opus is denied under agent-model-cap",
                _step_flow("'Check the guard diff.'", "agentType: 'reviewer', model: 'opus'"))


# ---- J: the round rows, one home (decision agent-model-cap). The record's round table names the model each round runs on, and
# the guard reads it, so a changed row changes the verdict with no code edit. A record with no round row, or no record at all,
# keeps the verdicts the role row and the step-up give.
ROUND_HAIKU_TWO_POINTER = role_table("roundhaiku", ROLE_TABLE_RULES + "\n" + ROUND_TABLE_HEAD + "| reviewer | 2 | haiku | high |\n")
ROUND_HAIKU_TWO_CFG = role_config("roundhaiku", ROUND_HAIKU_TWO_POINTER)
# Case 3: the record's second-round row names haiku, but the Sonnet floor refuses a reviewer on haiku whatever a round row
# says (owner, Dec 13 2026: haiku is for Explore and record-writer only). The round row cannot lift the floor.
role_floor_refuse("role-model: round row: a record whose reviewer round 2 row names haiku still floor-denies a round 2 reviewer on haiku",
                  "reviewer", "haiku", "Round 2 of 3. Re-check the diff.", config=ROUND_HAIKU_TWO_CFG,
                  carries=("Sonnet is the floor for this role",))
# The same record does not open the first round without the guard marker: the first-round row does not lift an unmarked brief.
role_model_allow("role-model: round row: a record whose reviewer round 2 row names haiku does not deny an unmarked round 1 "
                 "reviewer on sonnet (its row is sonnet)", "reviewer", "sonnet", "Round 1 of 3. Check the diff.",
                 config=ROUND_HAIKU_TWO_CFG)
# A round row only lifts a reviewer above its row. The record's third-round row names haiku, below the reviewer's sonnet row,
# so it lowers nothing: a third-round reviewer on sonnet is allowed (owner, Dec 13 2026: reviewer row sonnet).
ROUND_HAIKU_THREE_POINTER = role_table("roundhaikuthree", ROLE_TABLE_RULES + "\n" + ROUND_TABLE_HEAD + "| reviewer | 3 | haiku | xhigh |\n")
ROUND_HAIKU_THREE_CFG = role_config("roundhaikuthree", ROUND_HAIKU_THREE_POINTER)
role_model_allow("role-model: round row: a record whose reviewer round 3 row names haiku does not lower a round 3 reviewer on sonnet",
                 "reviewer", "sonnet", "Round 3 of 3. Re-check the diff.", config=ROUND_HAIKU_THREE_CFG)

# Case 4: with no decision record the round rows read as absent, and the spawn passes on the fallback rows.
role_model_allow("role-model: no decision record, a reviewer round 1 on sonnet passes silently",
                 "reviewer", "sonnet", "Round 1 of 3. Check the diff.", config=ROLE_MISSING_CFG)
# A missing record must not turn the step-up's refusal of a second-round reviewer on haiku into an allow. The constant
# refuses it, and the record's absence changes nothing. The round-row reader must keep this refusal.
add("role-model: no decision record still refuses a round 2 reviewer on haiku (the floor)", "deny", "agent-model-floor",
    tool="Agent", config=ROLE_MISSING_CFG, carries=("Sonnet is the floor for this role",),
    **role_input("reviewer", "haiku", "Round 2 of 3. Re-check the diff."))
# With no decision record the step-up cannot fill the model, so its remedy says the spawn hook does not fill it, and never
# that the model is dropped. A remedy that always says the model is dropped is refused here.
add("floor step-up: no decision record, a round 2 reviewer with no model is denied, and its remedy says the spawn hook does not fill it",
    "deny", "roles-third-round-steps-up", tool="Agent", config=ROLE_MISSING_CFG,
    carries=("The spawn hook does not fill that model for this call.",), lacks=("Drop the model field",),
    **role_input("reviewer", None, "Round 2 of 3. Re-check the diff."))
# ---- L: the spawn hook fills a call's model and effort from its row (owner item 1180, ruling own-spawn-guard-fills-effort;
# decision agent-model-cap, "the fill"). A call that names no model gets its row's model, and a call that names no effort gets
# its row's effort, as one updatedInput the guard prints with no permissionDecision. An allowed call, or one an override lifts,
# is filled. A refused or asked call gets no rewrite. Each expected value is read from this checkout's decision record, through
# the guard's own readers, never typed here. A reader or row the checkout lacks fails its check with its name, never a crash.
FILL_KEPT = "kept"  # the key is absent, or still holds the call's own value: the call named it, so the fill leaves it alone
RECORD = os.path.join(REPO, "docs", "decisions", "agent-model-cap.md")
AUDIT_ROW = "Explore that audits or judges meaning, not a plain search"  # the Explore row the `Audit:` marker selects


class ReaderMissing(Exception):
    """A name or a row a check reads is not in this checkout. The check fails with this message."""


def guard_name(name):
    """A name the guard under test defines, read from its helper modules once the guard has loaded (guard.py re-exports
    only a few of them)."""
    _load_guard_module()
    for module in ("guard_agent_spawn", "guard_core"):
        found = sys.modules.get(module)
        if found is not None and hasattr(found, name):
            return getattr(found, name)
    raise ReaderMissing("the guard has no %s, so the value the check reads is missing" % name)


def record_cells(first, exact=False):
    """The cells of the first row of the decision record whose first cell names `first`: one of its comma-separated names
    with a parenthetical left out, or with `exact`, the whole first cell. Backticks are dropped from every cell."""
    try:
        with open(RECORD, encoding="utf-8") as handle:
            text = handle.read()
    except (OSError, ValueError):
        raise ReaderMissing("the agent-model record cannot be read")
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [cell.strip().replace("`", "") for cell in line.strip().strip("|").split("|")]
        names = [cells[0]] if exact else [part.strip() for part in re.sub(r"\([^)]*\)", "", cells[0]).split(",")]
        if first in names and len(cells) > 2:
            return cells
    raise ReaderMissing("the agent-model record has no row for %s" % first)


def effort_of(cell):
    """The level a row's Effort cell names: its first word when the guard's EFFORT_LEVELS holds it, else None."""
    word = re.match(r"\W*([A-Za-z]+)", cell)
    level = word.group(1).lower() if word else ""
    return level if level in guard_name("EFFORT_LEVELS") else None


def row_of(role):
    """(model, effort) of the role's own row: the model from the guard's role reader, the effort from the row's Effort cell."""
    model = (guard_name("role_model_table")(REPO) or {}).get(role)
    if model is None:
        raise ReaderMissing("the agent-model record has no model for %s" % role)
    return model, effort_of(record_cells(role)[2])


def round_of(role, rnd):
    """(model, effort) of the record's round row for `role` at round `rnd`, a number or `fix verifier`."""
    for name, number, word, text in guard_name("role_round_rows")(REPO) or ():
        if name == role and number == str(rnd):
            cells = [cell.strip().replace("`", "") for cell in text.strip().strip("|").split("|")]
            return word, effort_of(cells[3] if len(cells) > 3 else "")
    raise ReaderMissing("the agent-model record has no round row for %s at %s" % (role, rnd))


def audit_of():
    """(model, effort) of the Explore row the `Audit:` marker selects: its first ranked word, and its effort."""
    cells = record_cells(AUDIT_ROW, exact=True)
    word = re.match(r"\W*([A-Za-z]+)", cells[1])
    if not word:
        raise ReaderMissing("the audit row of the agent-model record names no model")
    return word.group(1).lower(), effort_of(cells[2])


def updated_input(stdout):
    """The updatedInput of the one line the guard printed, or None when it printed none."""
    try:
        parsed = json.loads((stdout or "").strip())
    except ValueError:
        return None
    block = parsed.get("hookSpecificOutput") if isinstance(parsed, dict) else None
    updated = block.get("updatedInput") if isinstance(block, dict) else None
    return updated if isinstance(updated, dict) else None


def fill_problem(updated, spawn, model, effort):
    """'' when the printed input fills the model and the effort as expected, else the one cause, named. A None is a key the
    row does not fill: it must be absent from the input."""
    for key, want, own in (("model", model, spawn.get("model")), ("effort", effort, spawn.get("effort"))):
        if want == FILL_KEPT:
            if key in updated and updated[key] != own:
                return "the %s was rewritten from %r to %r, and the call named it" % (key, own, updated[key])
        elif want is None:
            if key in updated:
                return "the %s was filled as %r, where its row gives none" % (key, updated[key])
        elif updated.get(key) != want:
            return "the %s is %r, want %r from its row" % (key, updated.get(key), want)
    return ""


def fill_check(spawn, expect, config=ROLE_REAL_CFG, env=None, tool="Agent"):
    """A check: the call is allowed, the guard prints one updatedInput, and that input fills the (model, effort) `expect()`
    returns. Each expected value is read when the check runs, so a missing reader fails the check by name."""
    def check():
        case = role_case(config, spawn, tool, env)
        got, reason = decide(case)
        if got != "allow":
            return False, "the call was %s (%s), want an allow that fills its row" % (got, reason[:90])
        updated = updated_input(case.get("stdout", ""))
        if updated is None:
            return False, "the allowed call printed no updatedInput, so nothing was filled from its row"
        try:
            model, effort = expect()
        except ReaderMissing as exc:
            return False, str(exc)
        problem = fill_problem(updated, spawn, model, effort)
        if problem:
            return False, problem
        return True, "allowed and filled from its row: model %s, effort %s" % (updated.get("model"), updated.get("effort"))
    return check


def refused_check(spawn, config=ROLE_REAL_CFG, env=None, rule=ROLE_MODEL_RULE):
    """A check: the call is refused under the role rule, and the guard prints no updatedInput for it."""
    def check():
        case = role_case(config, spawn, "Agent", env)
        got, reason = decide(case)
        if updated_input(case.get("stdout", "")) is not None:
            return False, "the refused call printed an updatedInput: a rewrite went out with a refusal"
        if got != "deny" or rule not in reason:
            return False, "the call was %s (%s), want a refusal under %s" % (got, reason[:90], rule)
        return True, "refused under %s, and no updatedInput" % rule
    return check


def override_fill_check():
    """A test-author on sonnet, lifted once by a typed override, runs on the lift line with its row's effort filled in."""
    config, session = role_config("ov-fill", REPO), "role-ov-fill"
    note = ov_type(config, session, "override")
    case = ov_case("Agent", dict(ROLE_OV_TEST_AUTHOR), NOGIT, config, session, 60)
    got, reason = decide(case)
    problem = ov_want(got, reason, "allow", ROLE_MODEL_RULE)
    if problem:
        return False, "the override did not lift the call: %s%s" % (problem, ("; " + note) if note else "")
    updated = updated_input(case.get("stdout", ""))
    if updated is None:
        return False, "the lifted call printed no updatedInput, so its row's effort was not filled"
    try:
        _model, effort = row_of("test-author")
    except ReaderMissing as exc:
        return False, str(exc)
    problem = fill_problem(updated, ROLE_OV_TEST_AUTHOR, FILL_KEPT, effort)
    return (not problem), (problem or "the lifted call is filled from its row: effort %s" % effort)


def unread_no_fill_check():
    """A decision record that cannot be read fills nothing and refuses nothing: a no-model builder is allowed, unrewritten."""
    case = role_case(ROLE_UNREADABLE_CFG, role_input("builder", None, "Fix the failing case."), "Agent", UNSET_DEFAULT)
    got, reason = decide(case)
    if got != "allow":
        return False, "the call was %s (%s), want an allow with no fill" % (got, reason[:90])
    if updated_input(case.get("stdout", "")) is not None:
        return False, "an unreadable record filled the call"
    return True, "allowed with no fill, since the record cannot be read"


# The fill checks. Each names the row it reads; a default env with no row (UNSET_DEFAULT, EMPTY_DEFAULT, SONNET_DEFAULT) is set
# on each no-model case, so the default variable never decides the result.
FILL_CHECKS = (
    ("role-model: fill: a builder with no model is filled from its row, the default unset",
     fill_check(role_input("builder", None, "Fix the failing case."), lambda: row_of("builder"),
                config=ROLE_UNPINNED_CFG, env=UNSET_DEFAULT)),
    ("role-model: fill: a builder with no model is filled from its row, the default empty",
     fill_check(role_input("builder", None, "Fix the failing case."), lambda: row_of("builder"),
                config=ROLE_UNPINNED_CFG, env=EMPTY_DEFAULT)),
    ("role-model: fill: a builder with no model is filled from its row, the default sonnet",
     fill_check(role_input("builder", None, "Fix the failing case."), lambda: row_of("builder"),
                config=ROLE_UNPINNED_CFG, env=SONNET_DEFAULT)),
    ("role-model: fill: a Task builder with no model is filled from its row, the default unset",
     fill_check(role_input("builder", None, "Fix the failing case."), lambda: row_of("builder"),
                tool="Task", config=ROLE_UNPINNED_CFG, env=UNSET_DEFAULT)),
    ("role-model: fill: general-purpose with no model is filled its row's model, the default unset",
     fill_check(role_input("general-purpose", None, "Find the file."), lambda: row_of("general-purpose"),
                config=ROLE_UNPINNED_CFG, env=UNSET_DEFAULT)),
    ("role-model: fill: claude with no model is filled its row's model, the default unset",
     fill_check(role_input("claude", None, "Find the file."), lambda: row_of("claude"),
                config=ROLE_UNPINNED_CFG, env=UNSET_DEFAULT)),
    ("role-model: fill: reviewer with no model is filled from its role row, the default unset",
     fill_check(role_input("reviewer", None, "Check the diff for typos."), lambda: row_of("reviewer"), env=UNSET_DEFAULT)),
    ("role-model: fill: Explore with no model is filled from its role row, the default unset",
     fill_check(role_input("Explore", None, "Audit the glossary for meaning drift."), lambda: row_of("Explore"),
                env=UNSET_DEFAULT)),
    ("role-model: fill: reviewer with no model on Round 2 of 3 is filled from the round 2 row",
     fill_check(role_input("reviewer", None, "Round 2 of 3. Re-check the diff."), lambda: round_of("reviewer", 2),
                env=UNSET_DEFAULT)),
    ("role-model: fill: reviewer with no model on Round 3 of 3 is filled from the round 3 row",
     fill_check(role_input("reviewer", None, "Round 3 of 3. Re-check the diff."), lambda: round_of("reviewer", 3),
                env=UNSET_DEFAULT)),
    ("role-model: fill: reviewer with no model on a fix verifier is filled from the fix verifier row",
     fill_check(role_input("reviewer", None, FIX_MARKER + ". Re-check the fix."), lambda: round_of("reviewer", "fix verifier"),
                env=UNSET_DEFAULT)),
    ("role-model: fill: Explore with no model and an Audit: first line is filled from the audit row",
     fill_check(role_input("Explore", None, "Audit: the glossary for meaning drift."), audit_of, env=UNSET_DEFAULT)),
    ("role-model: fill: Plan with no model is filled from its opus row",
     fill_check(role_input("Plan", None, "Plan the change."), lambda: row_of("Plan"), env=UNSET_DEFAULT)),
    ("role-model: fill: designer with no model is filled from its opus row",
     fill_check(role_input("designer", None, "Design the screen."), lambda: row_of("designer"), env=UNSET_DEFAULT)),
    ("role-model: fill: refuter with no model is filled from its opus row",
     fill_check(role_input(REFUTER, None, "Refute the change."), lambda: row_of(REFUTER), env=UNSET_DEFAULT)),
    # A call that names its own effort keeps it, and its model is still filled from its row.
    ("role-model: fill: a builder with no model and effort low keeps the low effort and is filled its row's model",
     fill_check(dict(role_input("builder", None, "Fix the failing case."), effort="low"),
                lambda: (row_of("builder")[0], FILL_KEPT), config=ROLE_UNPINNED_CFG, env=UNSET_DEFAULT)),
    # A reviewer that names sonnet keeps it, and takes the effort of its marked row.
    ("role-model: fill: reviewer on sonnet with a Round 2 of 3 line keeps sonnet and is filled the round 2 effort",
     fill_check(role_input("reviewer", "sonnet", "Round 2 of 3. Re-check the diff."),
                lambda: (FILL_KEPT, round_of("reviewer", 2)[1]))),
    ("role-model: fill: reviewer on sonnet with a Round 3 of 3 line keeps sonnet and is filled the round 3 effort",
     fill_check(role_input("reviewer", "sonnet", "Round 3 of 3. Re-check the diff."),
                lambda: (FILL_KEPT, round_of("reviewer", 3)[1]))),
    ("role-model: fill: test-author on sonnet, lifted by an override, is filled from its row",
     override_fill_check),
    ("role-model: fill: a refused test-author on haiku gets no updatedInput",
     refused_check(role_input("test-author", "haiku", "Write the failing cases."), rule="agent-model-floor")),
    ("role-model: fill: a decision record that cannot be read fills nothing and refuses nothing",
     unread_no_fill_check),
)
for _label, _check in FILL_CHECKS:
    LOG_CHECKS_EXTRA.append((_label, _check))

# The control: a call that names its own model and effort is allowed with nothing printed, so the fill never rewrites it.
add("role-model: fill: a builder that names its own sonnet and high effort is allowed with no rewrite", "allow", silent=True,
    tool="Agent", config=ROLE_REAL_CFG, prompt="Fix the failing case.", subagent_type="builder", model="sonnet",
    effort="high")


# ---- K: the live record's reviewer rows (decision agent-model-cap). These cases read this checkout's record. Each case
# below is an allow for a reviewer on sonnet: the first-round row, the fallback row, the second-round row and the
# fix verifier row all read sonnet, so the guard passes each one, with or without the marker or a Round line. Section I
# holds the first-round row's own reading, on a sonnet fixture, so it holds whatever the live row says. The Haiku and
# no-model allows are in section 28508's step-up block.
role_model_allow("role-model: round 1 reviewer on sonnet with the guard marker is allowed (the live 1 guard row is sonnet)",
                 "reviewer", "sonnet", REVIEW_GUARD_MARKER + "\nCheck the guard diff.")
role_model_allow("role-model: round 1 reviewer on sonnet with a Round 1 line and the guard marker is allowed (the live 1 guard "
                 "row is sonnet)", "reviewer", "sonnet", "Round 1 of 3. Check the guard diff.\n" + REVIEW_GUARD_MARKER)
workflow_allow("role-model: Workflow round 1 reviewer on sonnet with the guard marker is allowed (its row is sonnet)",
               _step_flow("'%s. Check the guard diff.'" % REVIEW_GUARD_MARKER, "agentType: 'reviewer', model: 'sonnet'"))
# With no round rows in the record, the fallback row stands in for the `1 guard` row, and that fallback reads sonnet.
role_model_allow("role-model: round 1 reviewer on sonnet with the guard marker is allowed with no round rows (the fallback row "
                 "is sonnet)", "reviewer", "sonnet", REVIEW_GUARD_MARKER + "\nCheck the guard diff.", config=ROLE_UNPINNED_CFG)
# Controls: a second round and a fix verifier keep their sonnet rows, with the marker on either.
role_model_allow("role-model: round 2 reviewer on sonnet with the guard marker is allowed (round 2 keeps its sonnet row)",
                 "reviewer", "sonnet", "Round 2 of 3. Check the guard diff.\n" + REVIEW_GUARD_MARKER)
role_model_allow("role-model: fix verifier: reviewer on sonnet with the guard marker on line two is allowed (the fix verifier row is "
                 "sonnet)", "reviewer", "sonnet", "Fix check. Confirm the fix to the named finding.\n" + REVIEW_GUARD_MARKER)
# A first-round reviewer on sonnet with no marker is allowed too: its row is sonnet, so the marker has nothing to add.
role_model_allow("role-model: round 1 reviewer on sonnet with no marker is allowed (its row is sonnet)",
                 "reviewer", "sonnet", "Check the guard diff.")


LOG_CHECKS = LOG_CHECKS + tuple(LOG_CHECKS_EXTRA)

# The log checkers tagged "windows". Each one reads a live process's start time (guard.py
# L1837-1905, the ctypes arm on Windows) or a PowerShell tokenizing rule (L307-320).
WINDOWS_CHECKERS = {
    powershell_backslash_case,
    wsl_script_tag_keeps_backslash_case,
    wsl_split_tag_keeps_backslash_case,
    process_start_ms_case,
    process_start_ms_windows_case,
    process_start_ms_windows_exited_case,
    process_start_ms_windows_exit_code_unreadable_case,
    session_is_live_case,
    session_is_live_backwards_clock_step_case,
    worktree_live_session_unreadable_case,
    worktree_live_session_two_spellings_case,
    worktree_live_session_path_unresolvable_case,
    # Each reads a `/c/` cwd through the Windows drive conversion, so it runs in the Windows slice.
    worktree_home_cwd_merge_case,
    worktree_home_cwd_shared_tree_case,
    worktree_home_cwd_builder_case,
    worktree_home_cwd_frozen_case,
    worktree_home_cwd_config_case,
    worktree_home_cwd_cap_case,
}
# audit-high: the fail-closed checks read no Windows-only code, but the Windows slice runs on
# every pull request, and a missing sibling is the Windows incident. They run in that slice too.
WINDOWS_CHECKERS.update(FAILCLOSED_CHECKS)
# load-brake: the checks that reach the real reader, whose Windows arm is ctypes (GlobalMemoryStatusEx
# and a process snapshot) that no Linux run exercises.
WINDOWS_CHECKERS.update(LB_CHECKS)
# override: a one-act override claimed by a rename let two Windows racers win (run 40296652083), and no
# Linux run shows it, so the claim cases run in the Windows slice.
WINDOWS_CHECKERS.update({ov_parallel_check, ov_take_race_check, ov_late_reader_check})


# --------------------------------------------------------------------------- prior work (rule spawn-searches-existing-builds)
# A build spawn names the prior work it searched, on a line of its own: `Prior work: #N (state) | branch <name>`, or
# `Prior work: none found for <words>`. A none passes only when a search of the session backs it: a builder or a lane needs
# an every-state pull-request listing and one branch or main search of the words; a test-author needs an item-search of the
# suite that holds 0 hits. A search an agent of the session ran counts too. A maker's Agent spawn carries the line here: a
# builder, a test-author, a record-writer or a designer. A lane start or a lane
# brief carries it in section 42910. A reader is exempt, since it makes nothing: a reviewer, an Explore, a refuter and a design
# reviewer. Each spawn below runs its role's model from the role table, so only the Prior work line can refuse
# it. The constants below are read by section 42910 too.
PW_RULE = "spawn-searches-existing-builds"
PW_LINE = "Prior work:"
PW_NONE = "Prior work: none found (searched origin/main hooks and lint, origin/roadmap steps, PR titles and branches)"
PW_NONE_FOR = "Prior work: none found for prior work"
PW_PR = "Prior work: #3285 (open) | branch lane-step-dup"
PW_BUILD = "Round 1 of 3. Start the fix."
# A refused none names the two searches a builder runs: the every-state pull-request listing, and one branch or main search.
PW_SEARCHES = ("--state all", ("git branch", "git for-each-ref", "git ls-remote", "git log --grep", "git grep"))
def pw_workflow(spawn):
    """The Workflow script whose one agent() call is `spawn`, a role_input dict. JSON's string form is a literal the
    guard's script scan reads, escapes decoded."""
    opts = ["prompt: %s" % json.dumps(spawn["prompt"], ensure_ascii=False)]
    for key, name in (("subagent_type", "agentType"), ("model", "model")):
        if spawn.get(key):
            opts.append("%s: %s" % (name, json.dumps(spawn[key])))
    return "await agent({%s})" % ", ".join(opts)


def pw_add(name, expected, rule=None, **case):
    """add(), with an Agent case sent as a Workflow agent() call. An Agent or Task call needs no Prior work line (owner,
    15:02 CST Dec 21, 2026: own words first, then retire the line-and-run refusal), so the line, none and run rules
    are judged where they still refuse: on a Workflow agent() call here, and on lanes in section 42910."""
    if case.get("tool") == "Agent":
        case["tool"] = "Workflow"
        if case.get("raw") is not None:
            case["raw"] = pw_raw_workflow(pw_workflow(json.loads(case["raw"])["tool_input"]))
        else:
            spawn = {key: case.pop(key) for key in ("prompt", "subagent_type", "model") if key in case}
            case["script"] = pw_workflow(spawn)
    add(name, expected, rule, **case)


pw_add("prior-work: a builder spawn with no Prior work line is refused", "deny", PW_RULE, carries=PW_LINE,
    config=ROLE_REAL_CFG, tool="Agent", **role_input("builder", "sonnet", PW_BUILD))
# The refusal prints the exact command, its words read from the brief (the words, not a placeholder).
pw_add("prior-work: a builder refusal prints the ready --prior-work command with the brief's own words", "deny", PW_RULE,
    carries="Ready command: `bin/item-search --prior-work start fix`",
    config=ROLE_REAL_CFG, tool="Agent", **role_input("builder", "sonnet", PW_BUILD))
pw_add("prior-work: a test-author spawn with no Prior work line is refused", "deny", PW_RULE, carries=PW_LINE,
    config=ROLE_REAL_CFG, tool="Agent", **role_input("test-author", "sonnet", "Write the failing cases."))
pw_add("prior-work: a builder spawn whose Prior work line is empty is refused", "deny", PW_RULE, carries=PW_LINE,
    config=ROLE_REAL_CFG, tool="Agent", **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_LINE))
pw_add("prior-work: a builder spawn whose Prior work line names a pull request is allowed", "allow",
    config=ROLE_REAL_CFG, tool="Agent", **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_PR))
# The transcripts the prior-work cases read. Each is one session's records: a request, a git status and a Read with an
# offset, then the searches that case makes. A none is judged on the searches in these records, never on the text alone.
PW_DIR = os.path.join(ROOT, "priorwork")
PW_PR_LIST = 'gh pr list --state all --search "prior work"'  # the every-state pull-request listing of the words
PW_LOG = 'git log --all --grep="prior work"'                   # one branch or main search of the words
PW_ITEM = 'bin/item-search --in tests/guard "prior work"'       # the item-search of the suite
PW_ZERO = "0 hits in tests/guard for prior work"
PW_HITS = "tests/guard/s40805-role-model.py:1600: prior work\n2 hits in tests/guard for prior work"
# The item-search a redirect or a pipe wraps (the incident: `item-search --in <suite> <words> 2>&1 | tail -2`). The words are
# `foo` and the store is `tests`, so the printed last line is the one the tool prints for no hit.
PW_FOO_NONE = "Prior work: none found for foo"
PW_FOO_ITEM = "bin/item-search --in tests foo"
PW_FOO_ZERO = "0 hits in tests for foo"
# A parenthesised qualifier after n/a or a bare none names nothing; one after a pull-request number names that pull request.
PW_NA_QUALIFIED = "Prior work: n/a (new area)"
PW_BARE_QUALIFIED = "Prior work: none (checked open PRs)"
PW_NAMED_PAREN = "Prior work: #3560 (merged) reused"
# The none for `prune`: its words end at a parenthesis or an em dash, so a qualifier after them is no word the searches hold.
PW_NONE_PRUNE = "Prior work: none found for prune"
PW_NONE_PRUNE_PAREN = "Prior work: none found for prune (checked open PRs)"
PW_NONE_PRUNE_DASH = "Prior work: none found for prune — checked open PRs"
# Two terms, each with its own qualifier: the words after the first qualifier are a second term, so both must be searched.
PW_NONE_PRUNE_TWO = "Prior work: none found for prune (gh pr list), merge queue (git log)"
# Two terms, one root each in the brief: a none that a run of `prune stale` backs, since each term has a root in that run.
PW_NONE_PRUNE_STALE = "Prior work: none found for prune, stale"
PW_PRUNE_ALL = "gh pr list --state all --search prune"
PW_PRUNE_OPEN = "gh pr list --state open --search prune"
PW_PRUNE_CLOSED = "gh pr list --state closed --search prune"
PW_OTHER_OPEN = 'gh pr list --state open --search "merge queue"'
PW_OTHER_CLOSED = 'gh pr list --state closed --search "merge queue"'
PW_OTHER_ALL = 'gh pr list --state all --search "merge queue"'
PW_BRANCH_LIST = "git branch -a"


def pw_path(name):
    """The transcript of one prior-work case, a JSONL file under PW_DIR (or, for `unreadable`, a folder of that name)."""
    return os.path.join(PW_DIR, name + ".jsonl")


def pw_bash(tool_id, command, result=""):
    """One Bash call and its result."""
    return [role_use(tool_id, "Bash", {"command": command}), role_result(tool_id, result)]


def pw_powershell(tool_id, command, result=""):
    """One PowerShell call and its result."""
    return [role_use(tool_id, "PowerShell", {"command": command}), role_result(tool_id, result)]


def pw_mcp(tool_id, name, tool_input, result="[]"):
    """One call to the MCP tool `name` and its result."""
    return [role_use(tool_id, name, tool_input), role_result(tool_id, result)]


PW_SEARCH_LINES = pw_bash("pw1", PW_PR_LIST, "[]") + pw_bash("pw2", PW_LOG, "")
# A --prior-work run (decision shared-savings-every-surface, Read A) and the output the spawn check reads: `sources searched: N/N`
# is the line before the last, and N/N names the sources that ran. Each run's words share a root with the brief it is judged with.
PW_BUILD_PRUNE = "Round 1 of 3. Prune the stale feed."
PW_BUILD_MQ = "Round 1 of 3. Prune the stale merge queue."  # a brief that shares a word with each term of a two-term none
PW_BRIEF_ONE_ROOT = "Prune."  # a brief with one non-stop root: a one-word none passes on a run that holds that word
PW_OUT_PRIOR = "sources searched: 9/9\n0 hits in docs/decisions for prior work"
PW_OUT_PRUNE = "docs/decisions/feed.md:1: Prune the feed.\nsources searched: 9/9\n1 hits in docs/decisions for prune"
PW_OUT_GAP = "unknown: pull requests (gh not logged in)\nsources searched: 8/9\n0 hits in docs/decisions for prune"
PW_OUT_OTHER = "sources searched: 9/9\n0 hits in docs/decisions for merge queue"
PW_RUN_PRIOR = pw_bash("pw60", "bin/item-search --prior-work prior work", PW_OUT_PRIOR)
PW_RUN_PRUNE = pw_bash("pw61", "bin/item-search --prior-work prune", PW_OUT_PRUNE)
PW_RUN_OTHER = pw_bash("pw62", "bin/item-search --prior-work merge queue", PW_OUT_OTHER)
PW_RUN_GAP = pw_bash("pw63", "bin/item-search --prior-work prune", PW_OUT_GAP)
# A run of two roots of the brief with one source unknown: a named line that names the unknown source backs on it.
PW_OUT_GAP_STALE = "unknown: pull requests (gh not logged in)\nsources searched: 8/9\n0 hits in docs/decisions for prune stale"
PW_RUN_GAP_STALE = pw_bash("pw81", "bin/item-search --prior-work prune stale", PW_OUT_GAP_STALE)
PW_GREP_PRUNE = pw_bash("pw64", "grep -rn prune docs/decisions", "docs/decisions/feed.md:1: Prune the feed.")


def pw_session(*searches):
    """A session's records: a request, a git status and a Read with an offset, then each search in order."""
    head = [role_said("Start the lane's build."), role_use("pw0", "Bash", {"command": "git status --short"}),
            role_result("pw0", ""), role_use("pw9", "Read", {"file_path": "README.md", "offset": 1, "limit": 20}),
            role_result("pw9", "# claude-settings")]
    return head + [line for search in searches for line in search]


def pw_timed(lines, when, session="session_A"):
    """The records of `lines` with a timestamp and a session id, as a transcript record carries them. The session starts at
    its first record's timestamp, so a run stamped before that time is older than the session."""
    out = []
    for line in lines:
        record = json.loads(line)
        record["timestamp"] = when
        record["sessionId"] = session
        out.append(json.dumps(record))
    return out


PW_SESSION_START = "2026-12-06T10:00:00Z"  # the first record of a stamped session
PW_OUT_STALE = "sources searched: 9/9\n1 hits in docs/decisions for prune stale"  # a run of two words of the brief
PW_OUT_CRLF = "sources searched: 9/9\r\n1 hits in docs/decisions for prune stale\r\n"  # the same run, with CRLF line ends
PW_OUT_STOP = "sources searched: 9/9\n0 hits in docs/decisions for and"  # a run whose only word is a stop word
PW_OUT_UNKNOWN_NOTES = ("unknown: docs/notes (a file of it could not be read)\nsources searched: 8/9\n"
                        "0 hits in docs/decisions for prune stale")  # a store the run could not read
PW_OUT_BOTH = "sources searched: 9/9\n1 hits in docs/decisions for prune merge queue"
PW_OUT_PRUNE_MERGE = "sources searched: 9/9\n1 hits in docs/decisions for prune merge"  # a run of one root of each term
PW_OUT_STOP_ROOT = "sources searched: 9/9\n0 hits in docs/decisions for and the prune"  # stop words and one root the brief shares
PW_NONE_THREE = "Prior work: none found for prune stale feed, merge queue lane"  # two terms of three roots each
PW_BUILD_STOP = "Round 1 of 3. Prune and feed the stale queue."  # a brief whose stop words are no root


# A --prior-work run piped into a filter (decision spawn-searches-existing-builds). PW_OUT_LONG is a run of 24 hit lines: its
# sources line comes first and again just before its last line. A filter that cuts before that last line leaves the run unbacked.
PW_OUT_LONG_HITS = ["docs/decisions/feed-%d.md:1: Prune the stale feed %d." % (n, n) for n in range(1, 25)]
PW_OUT_LONG_LINES = (["sources searched: 9/9"] + PW_OUT_LONG_HITS
                     + ["sources searched: 9/9", "24 hits in docs/decisions for prune stale"])
PW_OUT_HEAD12 = "\n".join(PW_OUT_LONG_LINES[:12])  # `| head -12`: the first 12 lines, the last one cut off
PW_OUT_HEAD14 = "\n".join(PW_OUT_LONG_LINES[:14])  # `| cut -c1-300 | head -14`
PW_OUT_SELECT20 = "".join(line + "\r\n" for line in PW_OUT_LONG_LINES[:20])  # `| Select-Object -First 20`, CRLF ends
PW_OUT_LAST_LINE = PW_OUT_LONG_LINES[-1]  # `| tail -1`: the last line alone, no sources line
PW_OUT_TAIL_TWO = "\n".join(PW_OUT_LONG_LINES[-2:])  # `| tail -2`: the second sources line, then the last line
PW_OUT_PRUNE_TAIL_TWO = "\n".join(PW_OUT_PRUNE.splitlines()[-2:])  # `| tail -2` of a run that printed a hit: the hit line is cut

# Closest matches: a run with no hit prints its closest steps and records, and its last line names the first step. The sources
# lines stay plain, so an older guard still counts the run (lint/test_item_search.py measures each shape).
PW_OUT_CLOSEST = ("sources searched: 9/9\nclosest step: beta-step: Feed the stale lanes.\n"
                  "closest record: docs/decisions/feed-queue.md: Feed the queue later.\n"
                  "sources searched: 9/9\n0 hits in docs/decisions for prune (closest: beta-step)")
PW_NONE_PRUNE_CLOSEST = "Prior work: none found for prune (closest: beta-step, unrelated because it only holds the lanes)"
PW_NONE_PRUNE_CLOSEST_NESTED = "Prior work: none found for prune (closest: beta-step, unrelated because it holds the lanes (not the feed))"
PW_NONE_PRUNE_CLOSEST_ALPHA = "Prior work: none found for prune (closest: alpha-beta-step, unrelated because it only holds the lanes)"
PW_NONE_PRUNE_CLOSEST_PREFIX = "Prior work: none found for prune (closest: beta-step-2, unrelated because it only holds the lanes)"
# A run that showed 100 of its 150 hits: the unshown-hits line sits before the closing sources line.
PW_OUT_MORE = ("sources searched: 9/9\ndocs/decisions/feed.md:1: Prune the feed.\nshowing 100 of 150\n"
               "sources searched: 9/9\n150 hits in docs/decisions for prune")


PW_LINES = {
    "unsearched": pw_session(),
    "both": pw_session(PW_SEARCH_LINES),
    "pr-only": pw_session(pw_bash("pw3", PW_PR_LIST, "[]")),
    "branch-only": pw_session(pw_bash("pw4", PW_LOG, "")),
    "pr-open": pw_session(pw_bash("pw5", 'gh pr list --state open --search "prior work"', "[]"), pw_bash("pw6", PW_LOG, "")),
    "pr-other-words": pw_session(pw_bash("pw7", 'gh pr list --state all --search "merge queue"', "[]"),
                                 pw_bash("pw8", PW_LOG, "")),
    "zero-item": pw_session(pw_bash("pw10", PW_ITEM, PW_ZERO)),
    "mcp": pw_session(pw_mcp("pw11", "mcp__github__search_pull_requests", {"query": "repo:o/r prior work"}),
                      pw_bash("pw12", PW_LOG, "")),
    "mcp-prefix": pw_session(pw_mcp("pw13", "mcp__gitlab__list_pull_requests", {"query": "prior work"}),
                             pw_bash("pw14", PW_LOG, "")),
    "mcp-get": pw_session(pw_mcp("pw15", "mcp__github__get_pull_request", {"pull_number": 3285}),
                          pw_bash("pw16", PW_LOG, "")),
    "mcp-plugin": pw_session(
        pw_mcp("pw21", "mcp__plugin_github_github__search_pull_requests", {"query": "repo:o/r prior work"}),
        pw_bash("pw22", PW_LOG, "")),
    "mcp-plugin-me": pw_session(pw_mcp("pw23", "mcp__plugin_github_github__get_me", {}),
                                pw_bash("pw24", PW_LOG, "")),
    "agent": pw_session(),  # its agent ran both searches: see write_pw_transcripts
    "test-zero": pw_session(pw_bash("pw17", PW_ITEM, PW_ZERO)),
    "test-hits": pw_session(pw_bash("pw18", PW_ITEM, PW_HITS)),
    "test-other": pw_session(pw_bash("pw19", 'bin/item-search --in tests/guard "merge queue"',
                                     "0 hits in tests/guard for merge queue")),
    "test-stores": pw_session(pw_bash("pw20", 'bin/item-search "prior work"', "0 hits in docs/decisions, docs/debts for prior work")),
    "prune-all-branch": pw_session(pw_bash("pw25", PW_PRUNE_ALL, "[]"), pw_bash("pw26", PW_BRANCH_LIST, "  main")),
    "prune-open-closed": pw_session(pw_bash("pw27", PW_PRUNE_OPEN, "[]"), pw_bash("pw28", PW_PRUNE_CLOSED, "[]"),
                                    pw_bash("pw29", PW_BRANCH_LIST, "  main")),
    "prune-open-branch": pw_session(pw_bash("pw30", PW_PRUNE_OPEN, "[]"), pw_bash("pw31", PW_BRANCH_LIST, "  main")),
    "prune-open-closed-other": pw_session(pw_bash("pw32", PW_OTHER_OPEN, "[]"), pw_bash("pw33", PW_OTHER_CLOSED, "[]"),
                                          pw_bash("pw34", PW_BRANCH_LIST, "  main")),
    "prune-mq-all-branch": pw_session(pw_bash("pw35", PW_PRUNE_ALL, "[]"), pw_bash("pw36", PW_OTHER_ALL, "[]"),
                                      pw_bash("pw37", PW_BRANCH_LIST, "  main")),
    "test-foo-stderr": pw_session(pw_bash("pw40", PW_FOO_ITEM + " 2>&1", PW_FOO_ZERO)),
    "test-foo-tail": pw_session(pw_bash("pw41", PW_FOO_ITEM + " | tail -2", PW_FOO_ZERO)),
    "test-foo-stderr-tail": pw_session(pw_bash("pw42", PW_FOO_ITEM + " 2>&1 | tail -3", PW_FOO_ZERO)),
    "test-foo-grep": pw_session(pw_bash("pw43", PW_FOO_ITEM + " | grep -v x", PW_FOO_ZERO)),
    "test-foo-head": pw_session(pw_bash("pw44", PW_FOO_ITEM + " | head -1", PW_FOO_ZERO)),
    # A quoted redirect-looking token is a search word: `'>'` and `">=3"` and `'2>&1'` each back the none for their words.
    "test-quoted-gt": pw_session(pw_bash("pw45", "bin/item-search --in tests '>' foo", "0 hits in tests for > foo")),
    "test-quoted-gte": pw_session(pw_bash("pw46", 'bin/item-search --in tests ">=3"', "0 hits in tests for >=3")),
    "test-quoted-stderr": pw_session(pw_bash("pw47", "bin/item-search --in tests '2>&1'", "0 hits in tests for 2>&1")),
    # A quoted `'>'` is the only word and --in names tests: tests is the path, not a search word, so a none for tests is not backed.
    "test-widen-gt": pw_session(pw_bash("pw48", "bin/item-search '>' --in tests", "0 hits in tests for >")),
    # A tail whose count keeps no last line: the printed line is there, and the tail rule alone refuses it.
    "test-tail-0": pw_session(pw_bash("pw49", PW_FOO_ITEM + " | tail -0", PW_FOO_ZERO)),
    "test-tail-c5": pw_session(pw_bash("pw50", PW_FOO_ITEM + " | tail -c5", PW_FOO_ZERO)),
    "test-tail-plus2": pw_session(pw_bash("pw51", PW_FOO_ITEM + " | tail +2", PW_FOO_ZERO)),
    "test-tail-f": pw_session(pw_bash("pw52", PW_FOO_ITEM + " | tail -f", PW_FOO_ZERO)),
    # The same searches as above, each with a --prior-work run added: the none or the named line is backed by that run.
    "both-run": pw_session(PW_SEARCH_LINES, PW_RUN_PRIOR),
    "mcp-run": pw_session(pw_mcp("pw11", "mcp__github__search_pull_requests", {"query": "repo:o/r prior work"}),
                          pw_bash("pw12", PW_LOG, ""), PW_RUN_PRIOR),
    "mcp-plugin-run": pw_session(pw_mcp("pw21", "mcp__plugin_github_github__search_pull_requests",
                                        {"query": "repo:o/r prior work"}),
                                 pw_bash("pw22", PW_LOG, ""), PW_RUN_PRIOR),
    "prune-all-branch-run": pw_session(pw_bash("pw25", PW_PRUNE_ALL, "[]"), pw_bash("pw26", PW_BRANCH_LIST, "  main"),
                                       PW_RUN_PRUNE),
    "prune-mq-all-branch-run": pw_session(pw_bash("pw35", PW_PRUNE_ALL, "[]"), pw_bash("pw36", PW_OTHER_ALL, "[]"),
                                          pw_bash("pw37", PW_BRANCH_LIST, "  main"), PW_RUN_PRUNE),
    "prune-open-closed-run": pw_session(pw_bash("pw27", PW_PRUNE_OPEN, "[]"), pw_bash("pw28", PW_PRUNE_CLOSED, "[]"),
                                        pw_bash("pw29", PW_BRANCH_LIST, "  main"), PW_RUN_PRUNE),
    # The --prior-work runs the spawn check refuses: a one-keyword grep, a run of other words, a run with a source unknown,
    # and a none that has both searches but no run.
    "grep-prune": pw_session(PW_GREP_PRUNE),
    "run-other": pw_session(PW_RUN_OTHER),
    "run-gap": pw_session(PW_RUN_GAP),
    "run-gap-two": pw_session(PW_RUN_GAP_STALE),
    "run-full": pw_session(PW_RUN_PRUNE),
    "prune-all-branch-other": pw_session(pw_bash("pw65", PW_PRUNE_ALL, "[]"), pw_bash("pw66", PW_BRANCH_LIST, "  main"),
                                         PW_RUN_OTHER),
    # Runs of one or two words of a brief, a stop word, CRLF ends, a store the run could not read, and runs stamped before
    # the session or by another session.
    "run-two-roots": pw_session(pw_bash("pw70", "bin/item-search --prior-work prune stale", PW_OUT_STALE)),
    "run-stop-word": pw_session(pw_bash("pw71", "bin/item-search --prior-work and", PW_OUT_STOP)),
    "run-crlf": pw_session(pw_bash("pw72", "bin/item-search --prior-work prune stale", PW_OUT_CRLF)),
    "run-unknown-notes": pw_session(pw_bash("pw73", "bin/item-search --prior-work prune stale", PW_OUT_UNKNOWN_NOTES)),
    "run-stale-start": pw_timed(pw_session(), PW_SESSION_START)
    + pw_timed(pw_bash("pw74", "bin/item-search --prior-work prune stale", PW_OUT_STALE), "2026-12-05T09:00:00Z"),
    "run-other-session": pw_timed(pw_session(), PW_SESSION_START)
    + pw_timed(pw_bash("pw75", "bin/item-search --prior-work prune stale", PW_OUT_STALE), "2026-12-06T10:05:00Z",
               session="session_B"),
    "prune-mq-all-branch-both-run": pw_session(pw_bash("pw76", PW_PRUNE_ALL, "[]"), pw_bash("pw77", PW_OTHER_ALL, "[]"),
                                               pw_bash("pw78", PW_BRANCH_LIST, "  main"),
                                               pw_bash("pw79", "bin/item-search --prior-work prune merge queue", PW_OUT_BOTH)),
    # The depth rule: a none for one word backs on a run of two roots of the brief, and each term of a none needs its roots.
    "prune-all-branch-two": pw_session(pw_bash("pw82", PW_PRUNE_ALL, "[]"), pw_bash("pw83", PW_BRANCH_LIST, "  main"),
                                       pw_bash("pw84", "bin/item-search --prior-work prune stale", PW_OUT_STALE)),
    "prune-open-closed-two": pw_session(pw_bash("pw85", PW_PRUNE_OPEN, "[]"), pw_bash("pw86", PW_PRUNE_CLOSED, "[]"),
                                        pw_bash("pw87", PW_BRANCH_LIST, "  main"),
                                        pw_bash("pw88", "bin/item-search --prior-work prune stale", PW_OUT_STALE)),
    "prune-merge-run": pw_session(pw_bash("pw89", "bin/item-search --prior-work prune merge", PW_OUT_PRUNE_MERGE)),
    "stop-root-run": pw_session(pw_bash("pw90", "bin/item-search --prior-work and the prune", PW_OUT_STOP_ROOT)),
    # Exists, and cannot be opened: the writer makes it unreadable after it is written.
    "unreadable-file": pw_session(pw_bash("pw91", "bin/item-search --prior-work prune stale", PW_OUT_STALE)),
    # The --prior-work run piped into a filter: a filter that keeps its sources line and last line backs it; one that cuts either
    # refuses the spawn, and the refusal quotes the filter.
    "pipe-kept-head": pw_session(pw_bash("pw92", "bin/item-search --prior-work prune stale 2>&1 | head -20", PW_OUT_STALE)),
    "pipe-kept-select": pw_session(pw_powershell("pw93", "bin/item-search --prior-work prune stale | Select-Object -First 20",
                                                 PW_OUT_CRLF)),
    "pipe-kept-tail-2": pw_session(pw_bash("pw94", "bin/item-search --prior-work prune stale | tail -2", PW_OUT_TAIL_TWO)),
    "pipe-cut-head": pw_session(pw_bash("pw95", "bin/item-search --prior-work prune stale | head -12", PW_OUT_HEAD12)),
    "pipe-cut-head-cut": pw_session(pw_bash("pw96", "bin/item-search --prior-work prune stale | cut -c1-300 | head -14",
                                            PW_OUT_HEAD14)),
    "pipe-cut-select": pw_session(pw_powershell("pw97", "bin/item-search --prior-work prune stale | Select-Object -First 20",
                                                PW_OUT_SELECT20)),
    "pipe-cut-tail-1": pw_session(pw_bash("pw98", "bin/item-search --prior-work prune stale | tail -1", PW_OUT_LAST_LINE)),
    "pipe-bare-none-tail-2": pw_session(pw_bash("pw101", "bin/item-search --prior-work prune | tail -2", PW_OUT_PRUNE_TAIL_TWO)),
    "prune-closest": pw_session(pw_bash("pw99", "bin/item-search --prior-work prune", PW_OUT_CLOSEST)),
    "prune-more": pw_session(pw_bash("pw100", "bin/item-search --prior-work prune", PW_OUT_MORE)),
}


# On Windows chmod 0 does not stop a read, so the guard would read the file and print no note. The fixture holds the file
# open with no sharing instead, so another process's open fails as an unopenable file's does on POSIX. Each handle is
# released before the run folder goes (RELEASE_BEFORE_CLEANUP in hooks/test_guard.py), or Windows keeps the folder.
UNOPENABLE_HANDLES = []


def hold_unopenable(path):
    """Open `path` for read with no sharing, and keep the handle until release_unopenable closes it."""
    import ctypes
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.restype = ctypes.c_void_p
    kernel32.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
                                     ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    # GENERIC_READ, a share mode of 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL
    handle = kernel32.CreateFileW(path, 0x80000000, 0, None, 3, 0x80, None)
    if handle in (None, ctypes.c_void_p(-1).value):
        raise OSError(ctypes.get_last_error(), "could not hold %s open with no sharing" % path)
    UNOPENABLE_HANDLES.append((kernel32, handle))


def release_unopenable():
    """Close each handle hold_unopenable kept. A second call does nothing."""
    while UNOPENABLE_HANDLES:
        kernel32, handle = UNOPENABLE_HANDLES.pop()
        kernel32.CloseHandle(handle)


RELEASE_BEFORE_CLEANUP.append(release_unopenable)
atexit.register(release_unopenable)


def write_pw_transcripts():
    """Write each prior-work transcript as JSONL, the `agent` session's agent transcript beside it, and the `unreadable`
    folder: a transcript path the guard's open fails on."""
    os.makedirs(PW_DIR, exist_ok=True)
    for name, lines in PW_LINES.items():
        with open(pw_path(name), "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
    agent_dir = os.path.join(PW_DIR, "agent", "subagents")  # agent_transcript_dir: the session's path minus .jsonl, then the subagents/ folder
    os.makedirs(agent_dir, exist_ok=True)
    with open(os.path.join(agent_dir, "agent-a1.jsonl"), "w", encoding="utf-8") as handle:
        handle.write("\n".join(pw_session(PW_SEARCH_LINES + PW_RUN_PRIOR)) + "\n")
    os.makedirs(pw_path("unreadable"), exist_ok=True)
    if os.name == "nt":
        hold_unopenable(pw_path("unreadable-file"))
    else:
        os.chmod(pw_path("unreadable-file"), 0)  # a file that exists and cannot be opened: no read of it succeeds


lazy_fixture([pw_path(name) for name in PW_LINES] + [pw_path("unreadable")], write_pw_transcripts)

pw_add("prior-work: a builder spawn whose Prior work line says none found is refused with no search in its transcript", "deny", PW_RULE,
    carries=PW_SEARCHES, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("unsearched"),
    **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_NONE))
def pw_raw_spawn(role, model, prompt, tool="Agent"):
    """A spawn's payload as the harness sends it. decide() adds the default Prior work line to a build spawn with none, so a
    reader's row sends its payload raw: the guard reads it with no line, and a reader added to the build roles is refused."""
    return json.dumps({"tool_name": tool, "tool_input": role_input(role, model, prompt)})


def pw_raw_workflow(script):
    """A Workflow payload as the harness sends it. Sent raw, decide() adds no default Prior work line to the script's agent() calls."""
    return json.dumps({"tool_name": "Workflow", "tool_input": {"script": script}})


pw_add("prior-work: a reviewer spawn with no Prior work line is allowed", "allow",
    config=ROLE_REAL_CFG, tool="Agent", raw=pw_raw_spawn("reviewer", "sonnet", "Round 2 of 3. Review the diff."))
pw_add("prior-work: an Explore spawn with no Prior work line is allowed", "allow",
    config=ROLE_REAL_CFG, tool="Agent", raw=pw_raw_spawn("Explore", "haiku", "Find where X is defined."))
# A designer makes something, so its spawn names its prior work as a builder's does. A record-writer writes notes, debts and
# decisions, which get no write-time gate (owner, 08:54 CST Dec 17 2026), so it passes with no line, as the readers below do.
# Sent raw: decide() adds a default Prior work line to a build spawn sent any other way, which would hide the exemption.
pw_add("prior-work: a record-writer spawn with no Prior work line is allowed", "allow",
    config=ROLE_REAL_CFG, tool="Agent", raw=pw_raw_spawn("record-writer", "haiku", "Record the decision."))
pw_add("prior-work: a designer spawn with no Prior work line is refused", "deny", PW_RULE, carries=PW_LINE,
    config=ROLE_REAL_CFG, tool="Agent", **role_input("designer", "opus", "Draw the mockup."))
pw_add("prior-work: a designer spawn whose none found for its words is allowed when a --prior-work run, the pull-request listing and a branch search ran",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("both-run"),
    **role_input("designer", "opus", "Draw the mockup.\n" + PW_NONE_FOR))
pw_add("prior-work: a refuter spawn with no Prior work line is allowed", "allow",
    config=ROLE_REAL_CFG, tool="Agent", raw=pw_raw_spawn(REFUTER, "opus", "Refute the plan."))
pw_add("prior-work: a design-reviewer spawn with no Prior work line is allowed", "allow",
    config=ROLE_REAL_CFG, tool="Agent", raw=pw_raw_spawn("design-reviewer", "sonnet", "Review the mockup."))
# Only an exempt role's spawn is exempt (rule spawn-searches-existing-builds). A Plan spawn and a spawn with no subagent_type are
# judged, since neither is a reader. A `plugin:` prefix does not hide a reader's role, and a `plugin:` builder is still judged.
pw_add("prior-work: a Plan spawn with no Prior work line is refused", "deny", PW_RULE, carries=PW_LINE,
    config=ROLE_REAL_CFG, tool="Agent", raw=pw_raw_spawn("Plan", "opus", "Plan the change."))
pw_add("prior-work: a spawn with no agentType and no Prior work line is refused", "deny", PW_RULE, carries=PW_LINE,
    config=ROLE_REAL_CFG, tool="Agent", raw=pw_raw_spawn(None, "sonnet", "Do the task."))
pw_add("prior-work: a plugin-prefixed reviewer spawn with no Prior work line is allowed", "allow",
    config=ROLE_REAL_CFG, tool="Agent", raw=pw_raw_spawn("plugin:reviewer", "sonnet", "Round 2 of 3. Review the diff."))
pw_add("prior-work: a plugin-prefixed builder spawn with no Prior work line is refused", "deny", PW_RULE, carries=PW_LINE,
    config=ROLE_REAL_CFG, tool="Agent", raw=pw_raw_spawn("plugin:builder", "sonnet", PW_BUILD))
# A blind spawn skips the prior-work check (rule spawn-searches-existing-builds, the blind tag): a designer whose first non-blank
# line is `Designer kind: blind`, and any other agent whose first non-blank line is `Blind: <reason>`. The designer brief is
# built from the design-explore template, so it is the brief that skill sends, with its Job and Device filled in.
BLIND_TEMPLATE = os.path.join(REPO, "skills", "design-explore", "blind-brief.md")
BLIND_JOB = "A courier hands a parcel to a customer at a door. The customer signs on the phone, and the parcel is checked off."
BLIND_DEVICE = "One phone, held in one hand, touch only."


def blind_template_brief():
    """A designer brief that follows skills/design-explore/blind-brief.md: its Designer line named, its Job and Device filled in,
    and its House rules and Deliver sections kept word for word from the template."""
    with open(BLIND_TEMPLATE, encoding="utf-8") as handle:
        template = handle.read()
    fixed = dict(re.findall(r"(?ms)^## (House rules|Deliver)\n(.*?)(?=^## |\Z)", template))
    return "\n".join(["Designer kind: blind", "Designer: packages-blind-1", "", "## Job", BLIND_JOB, "", "## Device",
                      BLIND_DEVICE, "", "## House rules", fixed["House rules"].strip(), "", "## Deliver",
                      fixed["Deliver"].strip(), ""])


pw_add("prior-work: a designer spawn whose brief follows the blind-brief template is allowed with no Prior work line", "allow",
    config=ROLE_REAL_CFG, tool="Agent", raw=pw_raw_spawn("designer", "opus", blind_template_brief()))
pw_add("prior-work: a builder spawn whose first line is a Blind tag is allowed with no Prior work line", "allow",
    config=ROLE_REAL_CFG, tool="Agent", raw=pw_raw_spawn("builder", "sonnet", "Blind: owner asked a blind build\n" + PW_BUILD))
# The tag counts only on the first non-blank line: a `Blind:` line after the brief's first line exempts nothing.
pw_add("prior-work: a builder spawn with Blind: on a later line and no Prior work line is refused", "deny", PW_RULE, carries=PW_LINE,
    config=ROLE_REAL_CFG, tool="Agent", raw=pw_raw_spawn("builder", "sonnet", PW_BUILD + "\nBlind: owner asked a blind build"))
# A quote or a heading mark in front of the tag is no tag: a first line `> Blind: x` or `# Blind: x` gets no exemption.
pw_add("prior-work: a builder spawn whose first line is a quoted Blind: tag and has no Prior work line is refused", "deny", PW_RULE,
    carries=PW_LINE, config=ROLE_REAL_CFG, tool="Agent", raw=pw_raw_spawn("builder", "sonnet", "> Blind: x\n" + PW_BUILD))
pw_add("prior-work: a builder spawn whose first line is a heading Blind: tag and has no Prior work line is refused", "deny", PW_RULE,
    carries=PW_LINE, config=ROLE_REAL_CFG, tool="Agent", raw=pw_raw_spawn("builder", "sonnet", "# Blind: x\n" + PW_BUILD))
# `Designer kind: blind` exempts a designer only. A builder, a test-author or a Plan spawn that opens with it is judged like
# any maker (decision spawn-searches-existing-builds, the blind tag).
pw_add("prior-work: a builder spawn whose first line is Designer kind: blind and has no Prior work line is refused", "deny", PW_RULE,
    carries=PW_LINE, config=ROLE_REAL_CFG, tool="Agent",
    raw=pw_raw_spawn("builder", "sonnet", "Designer kind: blind\n" + PW_BUILD))
pw_add("prior-work: a test-author spawn whose first line is Designer kind: blind and has no Prior work line is refused", "deny", PW_RULE,
    carries=PW_LINE, config=ROLE_REAL_CFG, tool="Agent",
    raw=pw_raw_spawn("test-author", "sonnet", "Designer kind: blind\nWrite the failing cases."))
pw_add("prior-work: a Plan spawn whose first line is Designer kind: blind and has no Prior work line is refused", "deny", PW_RULE,
    carries=PW_LINE, config=ROLE_REAL_CFG, tool="Agent",
    raw=pw_raw_spawn("Plan", "opus", "Designer kind: blind\nPlan the change."))
# A `Blind:` tag needs a reason, and a reason the Prior work reader reads as empty names nothing (guard_merge
# prior_work_lines: a `.`, a `_`, a backtick and a parenthesised qualifier are not words, and `,` or `|` split pieces).
# `n/a` and `tbd` are the bare forms; the rest are forms the reader reads as empty. Each is refused like a bare line.
BLIND_EMPTY_FORMS = ("n/a", "tbd", "n/a.", "tbd.", "_n/a_", "`n/a`", "n/a (new area)", "n/a, tbd", "n/a | tbd", "<reason>")
# A none is no reason either. The reader reads `none` and `none found` as a none, which names no thing the brief is blind to,
# so a blind tag that says only that is refused. The control, a real reason, is the allowed case above (`Blind: owner asked...`).
BLIND_NONE_FORMS = ("none", "none found")
for form in BLIND_EMPTY_FORMS + BLIND_NONE_FORMS:
    pw_add("prior-work: a builder spawn whose Blind: line says %s and has no Prior work line is refused" % form, "deny", PW_RULE,
        carries=PW_LINE, config=ROLE_REAL_CFG, tool="Agent",
        raw=pw_raw_spawn("builder", "sonnet", "Blind: %s\n%s" % (form, PW_BUILD)))
# A blind tag the guard cannot read does not skip a build spawn's check: the blind reader is missing from this guard copy, so
# the spawn is refused under the fail-closed reason, with the tag on its first line and no Prior work line. A reader's spawn
# never reaches the blind reader (its role is exempt), so a reviewer on the same copy is still allowed: the control.
BLIND_GONE_DIR = os.path.join(ROOT, "blind-gone")
BLIND_GONE_GUARD = os.path.join(BLIND_GONE_DIR, "hooks", "guard.py")


def build_blind_gone():
    # The guard copy as flipped_guard_path builds one: its modules and data, and the lint folder beside hooks (the guard
    # reads lint/layout.py from ../lint, and a copy without it crashes on every spawn).
    shutil.rmtree(BLIND_GONE_DIR, ignore_errors=True)
    hooks = os.path.dirname(BLIND_GONE_GUARD)
    mutate_shared.guard_tree(hooks)
    shutil.copytree(os.path.join(HERE, "..", "lint"), os.path.join(BLIND_GONE_DIR, "lint"),
                    ignore=shutil.ignore_patterns("__pycache__"))
    write(os.path.join(hooks, "blind_brief.py"), BROKEN_MODULE)


lazy_fixture([BLIND_GONE_GUARD], build_blind_gone)
add("prior-work: a builder spawn whose blind tag cannot be read is refused, not skipped, with no Prior work line", "deny", PW_RULE,
    carries=("cannot read whether its brief is tagged blind",), config=ROLE_REAL_CFG, tool="Agent", guard=BLIND_GONE_GUARD,
    raw=pw_raw_spawn("builder", "sonnet", "Blind: owner asked a blind build\n" + PW_BUILD))
pw_add("prior-work: a reviewer spawn on the copy whose blind reader is missing is allowed with no Prior work line", "allow",
    config=ROLE_REAL_CFG, tool="Agent", guard=BLIND_GONE_GUARD, raw=pw_raw_spawn("reviewer", "sonnet", "Round 2 of 3. Review the diff."))
# An Agent or Task call needs no line and no run (owner, 15:02 CST Dec 21, 2026: own words first, then retire). Sent raw, so
# decide() adds no default line. A Workflow agent() call with the same brief is still refused, below and in section 42910.
for tool in ("Agent", "Task"):
    add("prior-work: a %s builder spawn with no Prior work line and no run is allowed" % tool, "allow",
        config=ROLE_REAL_CFG, tool=tool, raw=pw_raw_spawn("builder", "sonnet", PW_BUILD, tool=tool))
    add("prior-work: a %s builder spawn whose none found rests on no search is allowed" % tool, "allow",
        config=ROLE_REAL_CFG, tool=tool, raw=pw_raw_spawn("builder", "sonnet", PW_BUILD + "\n" + PW_NONE, tool=tool))
# A blind tag on a Workflow agent() call: a real reason exempts, and a bare `-` names nothing. The payloads are raw, so
# decide() adds no default Prior work line that would pass the spawn anyway.
PW_WF_BLIND = 'await agent({agentType: "builder", model: "sonnet", prompt: `Blind: owner asked a blind build\nRound 1 of 3. Start the fix.`})'
PW_WF_BLANK = 'await agent({agentType: "builder", model: "sonnet", prompt: `Blind: -\nRound 1 of 3. Start the fix.`})'
pw_add("prior-work: a Workflow builder agent() call whose first line is a Blind tag with a reason is allowed with no Prior work line",
    "allow", config=ROLE_REAL_CFG, tool="Workflow", raw=pw_raw_workflow(PW_WF_BLIND))
pw_add("prior-work: a Workflow builder agent() call whose Blind: line says - and has no Prior work line is refused", "deny", PW_RULE,
    carries=PW_LINE, config=ROLE_REAL_CFG, tool="Workflow", raw=pw_raw_workflow(PW_WF_BLANK))
# A Workflow agent() call that builds still needs a Prior work line, which an Agent call does not. The prompt's Prior work line sits on its own line inside a
# template literal, so the line is read at a line start. A reviewer call is a reader's and passes with no line.
PW_WF_BUILDER = 'await agent({agentType: "builder", model: "sonnet", prompt: "Build the widget."})'
PW_WF_BUILDER_LINE = 'await agent({agentType: "builder", model: "sonnet", prompt: `Build the widget.\n' + PW_PR + '`})'
PW_WF_REVIEWER = 'await agent({agentType: "reviewer", model: "sonnet", prompt: "Round 2 of 3. Review the widget."})'
workflow_refuse("prior-work: a Workflow builder agent() call with no Prior work line is refused", PW_WF_BUILDER,
                rule=PW_RULE, carries=PW_LINE)
workflow_allow("prior-work: a Workflow builder agent() call whose prompt names a pull request is allowed", PW_WF_BUILDER_LINE)
workflow_allow("prior-work: a Workflow reviewer agent() call with no Prior work line is allowed", PW_WF_REVIEWER)
# A reader's spawn that comes first does not end the check: a builder after it, with no line, is still judged.
workflow_refuse("prior-work: a Workflow script whose reviewer spawn comes first, then a builder with no Prior work line, is refused",
                'await agent({agentType: "reviewer", model: "sonnet", prompt: "Round 2 of 3. Review the widget."}); '
                'await agent({agentType: "builder", model: "sonnet", prompt: "Build the widget."})',
                rule=PW_RULE, carries=PW_LINE)
# A line inside a ``` fence is a quoted example and names no prior work. A fenced example beside a real line outside the
# fence is allowed, since the real line counts.
PW_FENCED = "```\n" + PW_PR + "\n```"
pw_add("prior-work: a builder spawn whose only Prior work line sits inside a fence is refused", "deny", PW_RULE, carries=PW_LINE,
    config=ROLE_REAL_CFG, tool="Agent", **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_FENCED))
pw_add("prior-work: a builder spawn with a fenced example and an unsearched none outside the fence is refused", "deny", PW_RULE,
    carries=PW_SEARCHES, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("unsearched"),
    **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_FENCED + "\n" + PW_NONE))
# The marker with its colon outside the bold, and the marker as a numbered list item: each names the prior work it searched.
pw_add("prior-work: a builder spawn whose Prior work line has its colon outside the bold is refused with no search in its transcript",
    "deny", PW_RULE, carries=PW_SEARCHES, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("unsearched"),
    **role_input("builder", "sonnet", PW_BUILD + "\n**Prior work**: none found"))
pw_add("prior-work: a builder spawn whose Prior work line is a numbered list item is refused with no search in its transcript",
    "deny", PW_RULE, carries=PW_SEARCHES, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("unsearched"),
    **role_input("builder", "sonnet", PW_BUILD + "\n1. Prior work: none found"))
# An unfilled angle-bracket placeholder names no prior work: the brief template's own line, and a line of only brackets.
# Real text beside a bracket still names it, and so does the bare words `none found`.
PW_TEMPLATE = "Prior work: <#N|branch|none found>"
PW_BRACKETS_ONLY = "Prior work: <...>"
PW_REUSED = "Prior work: #3560 <reused>"
PW_BARE_NONE = "Prior work: none found"
pw_add("prior-work: a builder spawn whose Prior work line is the brief template's placeholder is refused", "deny", PW_RULE,
    carries=PW_LINE, config=ROLE_REAL_CFG, tool="Agent", **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_TEMPLATE))
pw_add("prior-work: a builder spawn whose Prior work line holds only angle brackets is refused", "deny", PW_RULE,
    carries=PW_LINE, config=ROLE_REAL_CFG, tool="Agent", **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_BRACKETS_ONLY))
pw_add("prior-work: a builder spawn whose Prior work line is the bare words none found is refused with no search in its transcript",
    "deny", PW_RULE, carries=PW_SEARCHES, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("unsearched"),
    **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_BARE_NONE))
pw_add("prior-work: a builder spawn whose Prior work line names a number beside a bracket is allowed", "allow",
    config=ROLE_REAL_CFG, tool="Agent", **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_REUSED))


# A line that names nothing: `n/a`, a dash or `tbd`, or a placeholder beside one of them. Each is refused, with or without a
# search in the transcript, since no search can back a line that names nothing.
pw_add("prior-work: a builder spawn whose Prior work line is n/a is refused", "deny", PW_RULE, carries=PW_LINE,
    config=ROLE_REAL_CFG, tool="Agent", **role_input("builder", "sonnet", PW_BUILD + "\nPrior work: n/a"))
pw_add("prior-work: a builder spawn whose Prior work line is a dash is refused", "deny", PW_RULE, carries=PW_LINE,
    config=ROLE_REAL_CFG, tool="Agent", **role_input("builder", "sonnet", PW_BUILD + "\nPrior work: -"))
pw_add("prior-work: a builder spawn whose Prior work line is tbd is refused", "deny", PW_RULE, carries=PW_LINE,
    config=ROLE_REAL_CFG, tool="Agent", **role_input("builder", "sonnet", PW_BUILD + "\nPrior work: tbd"))
pw_add("prior-work: a builder spawn whose Prior work line is a placeholder beside n/a is refused", "deny", PW_RULE,
    carries=PW_LINE, config=ROLE_REAL_CFG, tool="Agent",
    **role_input("builder", "sonnet", PW_BUILD + "\nPrior work: <#N|branch> | n/a"))
# A line that names a path is not resolved, and it passes only after a --prior-work run in the session (decision
# shared-savings-every-surface, Read A): with a readable transcript that holds no run, it is refused.
pw_add("prior-work: a builder spawn whose Prior work line names a path is refused with no --prior-work run in its transcript", "deny",
    PW_RULE, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("unsearched"),
    **role_input("builder", "sonnet", PW_BUILD + "\nPrior work: docs/decisions/spawn-searches-existing-builds.md"))
# A parenthesised qualifier after n/a, or after a bare none, names nothing. The same qualifier after a pull-request number names
# that pull request, so it passes: the control below holds the parser to the words before the parenthesis.
pw_add("prior-work: a builder spawn whose Prior work line is n/a with a parenthesised qualifier is refused", "deny", PW_RULE,
    carries=PW_LINE, config=ROLE_REAL_CFG, tool="Agent", **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_NA_QUALIFIED))
pw_add("prior-work: a builder spawn whose Prior work line is a bare none with a parenthesised qualifier is refused with no search in its transcript",
    "deny", PW_RULE, carries=PW_SEARCHES, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("unsearched"),
    **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_BARE_QUALIFIED))
pw_add("prior-work: a builder spawn whose Prior work line names a pull request with a parenthesised state is allowed", "allow",
    config=ROLE_REAL_CFG, tool="Agent", **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_NAMED_PAREN))

# A none names the two searches a builder runs. Without both, the none is refused and the refusal names them.
pw_add("prior-work: a builder spawn whose none found for its words is refused with no search in its transcript", "deny", PW_RULE,
    carries=PW_SEARCHES, lacks=("n/a", "tbd"), config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("unsearched"),
    **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_NONE_FOR))
pw_add("prior-work: a builder spawn whose none found for its words is refused when only the pull-request listing ran", "deny",
    PW_RULE, carries=PW_SEARCHES, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("pr-only"),
    **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_NONE_FOR))
pw_add("prior-work: a builder spawn whose none found for its words is refused when only a branch search ran", "deny", PW_RULE,
    carries=PW_SEARCHES, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("branch-only"),
    **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_NONE_FOR))
pw_add("prior-work: a builder spawn whose none found for its words is refused when the pull-request listing is not every state",
    "deny", PW_RULE, carries=PW_SEARCHES, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("pr-open"),
    **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_NONE_FOR))
pw_add("prior-work: a builder spawn whose none found for its words is refused when the pull-request listing holds other words",
    "deny", PW_RULE, carries=PW_SEARCHES, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("pr-other-words"),
    **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_NONE_FOR))
pw_add("prior-work: a builder spawn whose none found for its words is refused when only an item-search ran", "deny", PW_RULE,
    carries=PW_SEARCHES, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("zero-item"),
    **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_NONE_FOR))
pw_add("prior-work: a builder spawn whose none found for its words is allowed when a --prior-work run, the pull-request listing and a branch search ran",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("both-run"),
    **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_NONE_FOR))
pw_add("prior-work: a builder spawn whose none found for its words is allowed when an agent of its session ran both searches and a --prior-work run",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("agent"),
    **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_NONE_FOR))
pw_add("prior-work: a builder spawn whose none found for its words is allowed for the cloud form, a GitHub MCP pull-request search, a branch search and a --prior-work run",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("mcp-run"),
    **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_NONE_FOR))
pw_add("prior-work: a builder spawn whose none found for its words is allowed for the session connector form, a plugin GitHub MCP pull-request search, a branch search and a --prior-work run",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("mcp-plugin-run"),
    **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_NONE_FOR))
pw_add("prior-work: a builder spawn whose none found for its words is refused when the pull-request search is not a GitHub MCP tool",
    "deny", PW_RULE, carries=PW_SEARCHES, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("mcp-prefix"),
    **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_NONE_FOR))
pw_add("prior-work: a builder spawn whose none found for its words is refused when the GitHub MCP call reads one pull request",
    "deny", PW_RULE, carries=PW_SEARCHES, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("mcp-get"),
    **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_NONE_FOR))
pw_add("prior-work: a builder spawn whose none found for its words is refused when the session connector's call is not a pull-request search",
    "deny", PW_RULE, carries=PW_SEARCHES, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("mcp-plugin-me"),
    **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_NONE_FOR))
pw_add("prior-work: a builder spawn whose none found for its words is allowed when its transcript cannot be read", "allow",
    config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("unreadable"),
    **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_NONE_FOR))
# The words of a none end at a parenthesis or an em dash. A qualifier after them is no word that the searches must hold. A none
# for one word backs nothing, with or without the qualifier: a run must share two roots with the brief, and a none needs a root
# of each term, so a none for `prune` alone is never backed.
pw_add("prior-work: a builder spawn whose none found for prune, with a parenthesised qualifier, is allowed when an every-state listing, a branch search and a --prior-work run of two roots ran",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("prune-all-branch-two"),
    **role_input("builder", "sonnet", PW_BRIEF_ONE_ROOT + "\n" + PW_NONE_PRUNE_PAREN))
pw_add("prior-work: a builder spawn whose none found for prune, with an em dash before its qualifier, is allowed when an every-state listing, a branch search and a --prior-work run of two roots ran",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("prune-all-branch-two"),
    **role_input("builder", "sonnet", PW_BRIEF_ONE_ROOT + "\n" + PW_NONE_PRUNE_DASH))
# A none's words run on past a parenthesised qualifier when a comma follows it. Each term needs its own search: a search of
# `prune` alone does not back the second term, `merge queue`.
pw_add("prior-work: a builder spawn whose none found for prune, with a second term after its parenthesised qualifier, is refused when only the first term was searched",
    "deny", PW_RULE, carries=PW_SEARCHES, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("prune-all-branch"),
    **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_NONE_PRUNE_TWO))
pw_add("prior-work: a builder spawn whose none found for prune, with a second term after its parenthesised qualifier, is allowed when both terms were searched and a --prior-work run ran",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("prune-mq-all-branch-both-run"),
    **role_input("builder", "sonnet", PW_BUILD_MQ + "\n" + PW_NONE_PRUNE_TWO))
pw_add("prior-work: a builder spawn whose none found for prune, with a parenthesised qualifier, is refused with no search in its transcript",
    "deny", PW_RULE, carries=PW_SEARCHES, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("unsearched"),
    **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_NONE_PRUNE_PAREN))
# Two pull-request listings, open and closed as separate calls, are every state together. A none for one word backs on a run
# of two roots of the brief, so the listings and the run allow it.
pw_add("prior-work: a builder spawn whose none found for prune is allowed when the open and closed pull-request listings, a branch search and a --prior-work run of two roots ran",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("prune-open-closed-two"),
    **role_input("builder", "sonnet", PW_BRIEF_ONE_ROOT + "\n" + PW_NONE_PRUNE))
pw_add("prior-work: a builder spawn whose none found for prune is refused when only the open pull-request listing and a branch search ran",
    "deny", PW_RULE, carries=PW_SEARCHES, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("prune-open-branch"),
    **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_NONE_PRUNE))
pw_add("prior-work: a builder spawn whose none found for prune is refused when the open and closed pull-request listings hold other words",
    "deny", PW_RULE, carries=PW_SEARCHES, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("prune-open-closed-other"),
    **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_NONE_PRUNE))

# The forms of the Prior work line that the none cases above re-point, each with a backed none: the parser reads each form.
pw_add("prior-work: a builder spawn whose Prior work line has its colon outside the bold is allowed when a search and a --prior-work run back its none",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("both-run"),
    **role_input("builder", "sonnet", PW_BUILD + "\n**Prior work**: none found for prior work"))
pw_add("prior-work: a builder spawn whose Prior work line is a numbered list item is allowed when a search and a --prior-work run back its none",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("both-run"),
    **role_input("builder", "sonnet", PW_BUILD + "\n1. Prior work: none found for prior work"))
pw_add("prior-work: a builder spawn with a fenced example and a backed none outside the fence is allowed", "allow",
    config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("both-run"),
    **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_FENCED + "\n" + PW_NONE_FOR))

# A test-author's none means no covering case, so it is backed by an item-search of the suite with 0 hits, and by nothing else.
pw_add("prior-work: a test-author spawn whose none found for its words is allowed when an item-search of the suite holds 0 hits",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("test-zero"),
    **role_input("test-author", "sonnet", "Write the failing cases.\n" + PW_NONE_FOR))
pw_add("prior-work: a test-author spawn whose none found for its words is refused with only a pull-request listing and a branch search",
    "deny", PW_RULE, carries=("item-search",), config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("both"),
    **role_input("test-author", "sonnet", "Write the failing cases.\n" + PW_NONE_FOR))
pw_add("prior-work: a test-author spawn whose none found for its words is refused when the item-search holds hits", "deny", PW_RULE,
    carries=("item-search",), config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("test-hits"),
    **role_input("test-author", "sonnet", "Write the failing cases.\n" + PW_NONE_FOR))
pw_add("prior-work: a test-author spawn whose none found for its words is refused when the item-search holds 0 hits for other words",
    "deny", PW_RULE, carries=("item-search",), config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("test-other"),
    **role_input("test-author", "sonnet", "Write the failing cases.\n" + PW_NONE_FOR))
pw_add("prior-work: a test-author spawn whose none found for its words is refused when the item-search reads the default stores, not the suite",
    "deny", PW_RULE, carries=("item-search",), config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("test-stores"),
    **role_input("test-author", "sonnet", "Write the failing cases.\n" + PW_NONE_FOR))
# A redirect (`2>&1`) and a pipe into `tail` keep the tool's last line, so each backs a none as the plain call does. A pipe into a
# filter that may drop that line, or into `head`, does not: the printed text is then not the tool's last line.
pw_add("prior-work: a test-author spawn whose none found for foo is allowed when the item-search 2>&1 holds 0 hits",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("test-foo-stderr"),
    **role_input("test-author", "sonnet", "Write the failing cases.\n" + PW_FOO_NONE))
pw_add("prior-work: a test-author spawn whose none found for foo is allowed when the item-search pipes into tail -2",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("test-foo-tail"),
    **role_input("test-author", "sonnet", "Write the failing cases.\n" + PW_FOO_NONE))
pw_add("prior-work: a test-author spawn whose none found for foo is allowed when the item-search 2>&1 pipes into tail -3",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("test-foo-stderr-tail"),
    **role_input("test-author", "sonnet", "Write the failing cases.\n" + PW_FOO_NONE))
pw_add("prior-work: a test-author spawn whose none found for foo is refused when the item-search pipes into grep -v",
    "deny", PW_RULE, carries=("item-search",), config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("test-foo-grep"),
    **role_input("test-author", "sonnet", "Write the failing cases.\n" + PW_FOO_NONE))
pw_add("prior-work: a test-author spawn whose none found for foo is refused when the item-search pipes into head -1",
    "deny", PW_RULE, carries=("item-search",), config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("test-foo-head"),
    **role_input("test-author", "sonnet", "Write the failing cases.\n" + PW_FOO_NONE))
# A quoted `'>'` is a search word, so the none for foo that it and foo search is backed. Its unquoted form is covered in
# lint/test_item_search.py: its target is no word, and a redirected stdout leaves no printed line here to pair with.
pw_add("prior-work: a test-author spawn whose none found for foo is allowed when the item-search quotes > and searches foo",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("test-quoted-gt"),
    **role_input("test-author", "sonnet", "Write the failing cases.\n" + PW_FOO_NONE))
pw_add("prior-work: a test-author spawn whose none found for 3 is allowed when the item-search quotes >=3 as one word",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("test-quoted-gte"),
    **role_input("test-author", "sonnet", "Write the failing cases.\nPrior work: none found for 3"))
pw_add("prior-work: a test-author spawn whose none found for 2>&1 is allowed when the item-search quotes 2>&1 as one word",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("test-quoted-stderr"),
    **role_input("test-author", "sonnet", "Write the failing cases.\nPrior work: none found for 2>&1"))
pw_add("prior-work: a test-author spawn whose none found for tests is refused when the item-search's only word is a quoted > and tests is its path",
    "deny", PW_RULE, carries=("item-search",), config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("test-widen-gt"),
    **role_input("test-author", "sonnet", "Write the failing cases.\nPrior work: none found for tests"))
# Pins of the tail rule: each count or form is refused, the printed line notwithstanding. Green on the old code too.
pw_add("prior-work: a test-author spawn whose none found for foo is refused when the item-search pipes into tail -0",
    "deny", PW_RULE, carries=("item-search",), config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("test-tail-0"),
    **role_input("test-author", "sonnet", "Write the failing cases.\n" + PW_FOO_NONE))
pw_add("prior-work: a test-author spawn whose none found for foo is refused when the item-search pipes into tail -c5",
    "deny", PW_RULE, carries=("item-search",), config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("test-tail-c5"),
    **role_input("test-author", "sonnet", "Write the failing cases.\n" + PW_FOO_NONE))
pw_add("prior-work: a test-author spawn whose none found for foo is refused when the item-search pipes into tail +2",
    "deny", PW_RULE, carries=("item-search",), config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("test-tail-plus2"),
    **role_input("test-author", "sonnet", "Write the failing cases.\n" + PW_FOO_NONE))
pw_add("prior-work: a test-author spawn whose none found for foo is refused when the item-search pipes into tail -f",
    "deny", PW_RULE, carries=("item-search",), config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("test-tail-f"),
    **role_input("test-author", "sonnet", "Write the failing cases.\n" + PW_FOO_NONE))
# The --prior-work run piped into a filter (the rows above are the no-`--prior-work` tail rule, unchanged). A filter that keeps the
# run's sources line and last line backs the Prior work line; a filter that cuts either refuses it, and the refusal names the pipe.
pw_add("prior-work: a builder spawn whose Prior work line names a pull request is allowed when its --prior-work run piped into head -20 keeps both lines",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("pipe-kept-head"),
    **role_input("builder", "sonnet", PW_BUILD_PRUNE + "\n" + PW_PR))
pw_add("prior-work: a builder spawn whose Prior work line names a pull request is allowed when its --prior-work run piped into PowerShell's Select-Object keeps both CRLF lines",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("pipe-kept-select"),
    **role_input("builder", "sonnet", PW_BUILD_PRUNE + "\n" + PW_PR))
pw_add("prior-work: a builder spawn whose Prior work line names a pull request is allowed when its --prior-work run piped into tail -2 keeps both lines",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("pipe-kept-tail-2"),
    **role_input("builder", "sonnet", PW_BUILD_PRUNE + "\n" + PW_PR))
pw_add("prior-work: a builder spawn whose Prior work line names a pull request is refused when its --prior-work run piped into head -12 cut its last line, and the refusal names that pipe",
    "deny", PW_RULE, carries=("head -12",), config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("pipe-cut-head"),
    **role_input("builder", "sonnet", PW_BUILD_PRUNE + "\n" + PW_PR))
pw_add("prior-work: a builder spawn whose Prior work line names a pull request is refused when its --prior-work run piped into cut and head -14 cut its last line, and the refusal names that pipe",
    "deny", PW_RULE, carries=("head -14",), config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("pipe-cut-head-cut"),
    **role_input("builder", "sonnet", PW_BUILD_PRUNE + "\n" + PW_PR))
pw_add("prior-work: a builder spawn whose Prior work line names a pull request is refused when its --prior-work run piped into PowerShell's Select-Object cut its last line, and the refusal names that pipe",
    "deny", PW_RULE, carries=("Select-Object -First 20",), config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("pipe-cut-select"),
    **role_input("builder", "sonnet", PW_BUILD_PRUNE + "\n" + PW_PR))
pw_add("prior-work: a builder spawn whose Prior work line names a pull request is refused when its --prior-work run piped into tail -1 lost its sources line, and the refusal names that pipe",
    "deny", PW_RULE, carries=("tail -1",), config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("pipe-cut-tail-1"),
    **role_input("builder", "sonnet", PW_BUILD_PRUNE + "\n" + PW_PR))

# ---- the --prior-work run (decision shared-savings-every-surface, Read A): a Prior work line passes only after that run in the
# session, with words that share a root with the brief and with every source run. A named line needs the run as well. A line
# that names a branch in flight passes with the run. A none with both searches and no run is refused.
# A named line with a one-keyword grep, a run of other words, or a run with a source unknown that the line does not name, is refused.
pw_add("prior-work: a builder spawn whose Prior work line names a pull request is refused when its transcript holds only a one-keyword grep",
    "deny", PW_RULE, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("grep-prune"),
    **role_input("builder", "sonnet", PW_BUILD_PRUNE + "\n" + PW_PR))
pw_add("prior-work: a builder spawn whose Prior work line names a pull request is refused when its --prior-work run used words the brief does not share",
    "deny", PW_RULE, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("run-other"),
    **role_input("builder", "sonnet", PW_BUILD_PRUNE + "\n" + PW_PR))
# The unbacked-named and unbacked-none refusals print the ready command too, and it skips the command's own words.
READY_CMD = "Ready command: `bin/item-search --prior-work "
pw_add("prior-work: an unbacked named line's refusal prints the ready --prior-work command", "deny", PW_RULE, carries=READY_CMD,
    config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("run-other"),
    **role_input("builder", "sonnet", PW_BUILD_PRUNE + "\n" + PW_PR))
pw_add("prior-work: an unbacked none's refusal prints the ready --prior-work command", "deny", PW_RULE, carries=READY_CMD,
    config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("unsearched"),
    **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_NONE_FOR))
pw_add("prior-work: the ready command leaves out the command's own words", "deny", PW_RULE, carries=READY_CMD + "start fix run first then edit`",
    config=ROLE_REAL_CFG, tool="Agent",
    **role_input("builder", "sonnet", PW_BUILD + "\nRun ~/.claude/bin/item-search --prior-work first, then edit."))
pw_add("prior-work: a builder spawn whose Prior work line names a branch is refused when its --prior-work run left a source unknown and the line names no pull request",
    "deny", PW_RULE, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("run-gap-two"),
    **role_input("builder", "sonnet", PW_BUILD_PRUNE + "\nPrior work: branch lane-step-dup"))
pw_add("prior-work: a builder spawn whose Prior work line names a pull request is allowed when its --prior-work run left a source unknown and the line names that pull request",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("run-gap-two"),
    **role_input("builder", "sonnet", PW_BUILD_PRUNE + "\nPrior work: #3285 (open)"))
pw_add("prior-work: a builder spawn whose Prior work line names a pull request and a branch in flight is allowed after a --prior-work run that printed every source",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("run-two-roots"),
    **role_input("builder", "sonnet", PW_BUILD_PRUNE + "\n" + PW_PR))
# A none passes only with the run: both searches alone, or the run alone, is not enough for a builder's none.
pw_add("prior-work: a builder spawn whose none found for prune is refused when the pull-request listing and a branch search ran with no --prior-work run",
    "deny", PW_RULE, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("prune-all-branch"),
    **role_input("builder", "sonnet", PW_BUILD_PRUNE + "\n" + PW_NONE_PRUNE))
pw_add("prior-work: a builder spawn whose none found for prune, stale is allowed when a --prior-work run of both roots printed every source, with no pull-request listing or branch search",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("run-two-roots"),
    **role_input("builder", "sonnet", PW_BUILD_PRUNE + "\n" + PW_NONE_PRUNE_STALE))
pw_add("prior-work: a builder spawn whose none found for prune is refused when its --prior-work run used other words, though both searches ran",
    "deny", PW_RULE, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("prune-all-branch-other"),
    **role_input("builder", "sonnet", PW_BUILD_PRUNE + "\n" + PW_NONE_PRUNE))
pw_add("prior-work: a builder spawn whose none found for its words is refused when the pull-request listing and a branch search ran with no --prior-work run",
    "deny", PW_RULE, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("both"),
    **role_input("builder", "sonnet", PW_BUILD + "\n" + PW_NONE_FOR))


# ---- The --prior-work run backs a line only as its rules say. A none needs its run to share a root with every term of the
# none. A named or none line needs the run to share two non-stop words with the brief, or every word of a one-word brief. A
# stop word backs nothing. A run older than the session start, or run by another session, backs nothing. A CRLF run passes.
# A store the run could not read is named by its path.
pw_add("prior-work: a builder spawn whose none found for prune, merge queue is refused when its --prior-work run shares a word with the first term only",
    "deny", PW_RULE, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("run-two-roots"),
    **role_input("builder", "sonnet", PW_BUILD_MQ + "\n" + PW_NONE_PRUNE_TWO))
pw_add("prior-work: a builder spawn whose Prior work line names a pull request is refused when its --prior-work run shares one word with the brief",
    "deny", PW_RULE, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("run-full"),
    **role_input("builder", "sonnet", PW_BUILD_PRUNE + "\n" + PW_PR))
pw_add("prior-work: a builder spawn whose Prior work line names a pull request is allowed when its --prior-work run shares two words with the brief",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("run-two-roots"),
    **role_input("builder", "sonnet", PW_BUILD_PRUNE + "\n" + PW_PR))
pw_add("prior-work: a builder spawn whose Prior work line names a pull request is refused when its --prior-work run's only word is a stop word",
    "deny", PW_RULE, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("run-stop-word"),
    **role_input("builder", "sonnet", "Round 1 of 3. Prune and feed the stale queue.\n" + PW_PR))
pw_add("prior-work: a builder spawn whose Prior work line names a pull request is refused when its --prior-work run is older than the session start",
    "deny", PW_RULE, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("run-stale-start"),
    **role_input("builder", "sonnet", PW_BUILD_PRUNE + "\n" + PW_PR))
pw_add("prior-work: a builder spawn whose Prior work line names a pull request is refused when its --prior-work run was run by another session",
    "deny", PW_RULE, config=ROLE_REAL_CFG, tool="Agent", session="session_A", transcript=pw_path("run-other-session"),
    **role_input("builder", "sonnet", PW_BUILD_PRUNE + "\n" + PW_PR))
pw_add("prior-work: a builder spawn whose Prior work line names a pull request is allowed when the brief has one word and the run has it",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("run-full"),
    **role_input("builder", "sonnet", "Prune.\n" + PW_PR))
pw_add("prior-work: a builder spawn whose none found for prune is refused when its --prior-work run shares one word with the brief",
    "deny", PW_RULE, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("run-full"),
    **role_input("builder", "sonnet", PW_BUILD_PRUNE + "\n" + PW_NONE_PRUNE))
pw_add("prior-work: a builder spawn whose Prior work line names a pull request is allowed when its --prior-work run ends its lines in CRLF",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("run-crlf"),
    **role_input("builder", "sonnet", PW_BUILD_PRUNE + "\n" + PW_PR))
pw_add("prior-work: a builder spawn whose Prior work line names an unreadable store by its path is allowed when the run printed it unknown",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("run-unknown-notes"),
    **role_input("builder", "sonnet", PW_BUILD_PRUNE + "\nPrior work: docs/notes"))


# ---- closest matches (decision spawn-searches-existing-builds): a none over a run that printed a closest step names its closest id,
# and a none over a run that showed only part of its hits is refused. A none over a run with no closest step needs no id (the
# none-allowed cases above).
pw_add("prior-work: a builder spawn whose none found for prune is refused without the closest id when its --prior-work run printed a closest step",
    "deny", PW_RULE, carries=("closest",), config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("prune-closest"),
    **role_input("builder", "sonnet", PW_BRIEF_ONE_ROOT + "\n" + PW_NONE_PRUNE))
pw_add("prior-work: a builder spawn whose none found for prune names the closest id and says why it is unrelated is allowed",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("prune-closest"),
    **role_input("builder", "sonnet", PW_BRIEF_ONE_ROOT + "\n" + PW_NONE_PRUNE_CLOSEST))
pw_add("prior-work: a builder spawn whose none found for prune names the closest id, with a parenthesis inside its why, is allowed",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("prune-closest"),
    **role_input("builder", "sonnet", PW_BRIEF_ONE_ROOT + "\n" + PW_NONE_PRUNE_CLOSEST_NESTED))
# An id that holds the closest id as a part (`alpha-beta-step`) or as a prefix (`beta-step-2`) names another step, so the none is refused.
pw_add("prior-work: a builder spawn whose none found for prune names alpha-beta-step, not the closest beta-step, is refused",
    "deny", PW_RULE, carries=("closest",), config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("prune-closest"),
    **role_input("builder", "sonnet", PW_BRIEF_ONE_ROOT + "\n" + PW_NONE_PRUNE_CLOSEST_ALPHA))
pw_add("prior-work: a builder spawn whose none found for prune names beta-step-2, not the closest beta-step, is refused",
    "deny", PW_RULE, carries=("closest",), config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("prune-closest"),
    **role_input("builder", "sonnet", PW_BRIEF_ONE_ROOT + "\n" + PW_NONE_PRUNE_CLOSEST_PREFIX))
pw_add("prior-work: a builder spawn whose none found for prune is refused when its --prior-work run showed only part of its hits",
    "deny", PW_RULE, carries=(("showing", "not shown"),), config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("prune-more"),
    **role_input("builder", "sonnet", PW_BRIEF_ONE_ROOT + "\n" + PW_NONE_PRUNE))


# ---- the depth rule (decision shared-savings-every-surface, Read A): a none's every term needs its roots in the run, and the run
# needs two roots of the brief, or every root of a brief with fewer. A stop word is no root. A transcript that exists and cannot
# be opened backs nothing, and the spawn is allowed with a note that the transcript was unknown.
# A one-word none backs on a run that holds its word, when the brief has one root. Over a run that printed a hit, the none must name
# that hit and say why it is unrelated: a bare none is refused over the run-full hit, docs/decisions/feed.md.
pw_add("prior-work: a builder spawn whose bare none found for prune is refused when its brief has one root and its --prior-work run printed a hit",
    "deny", PW_RULE, carries=("docs/decisions/feed.md",), config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("run-full"),
    **role_input("builder", "sonnet", "Prune.\n" + PW_NONE_PRUNE))
PW_NONE_PRUNE_HIT = ("Prior work: none found for prune (hit: docs/decisions/feed.md, "
                     "unrelated because it is the feed prune, not this lane)")
pw_add("prior-work: a builder spawn whose none found for prune names the printed hit and says why it is unrelated is allowed when its brief has one root",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("run-full"),
    **role_input("builder", "sonnet", "Prune.\n" + PW_NONE_PRUNE_HIT))
# A pipe into `tail -2` keeps the count line but cuts the hit line, so the run's first hit is not in its output: a bare none is refused,
# and the refusal gives the remedy, the run with no pipe.
pw_add("prior-work: a builder spawn whose bare none found for prune is refused when its --prior-work run piped into tail -2 cut the hit line",
    "deny", PW_RULE, carries=("does not show its first hit",), config=ROLE_REAL_CFG, tool="Agent",
    transcript=pw_path("pipe-bare-none-tail-2"), **role_input("builder", "sonnet", "Prune.\n" + PW_NONE_PRUNE))
pw_add("prior-work: a builder spawn whose none found for prune is refused when its brief has one root and its --prior-work run lacks prune",
    "deny", PW_RULE, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("run-other"),
    **role_input("builder", "sonnet", "Prune.\n" + PW_NONE_PRUNE))
# Two terms of three roots each: a run of one root of each term shares a root with each, not two with each, so it backs nothing.
pw_add("prior-work: a builder spawn whose none found for two three-root terms is refused when its --prior-work run shares one root with each term",
    "deny", PW_RULE, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("prune-merge-run"),
    **role_input("builder", "sonnet", PW_BUILD_MQ + "\n" + PW_NONE_THREE))
# Stop words and one root of the brief: the brief needs two roots, and `and` and `the` are no root, so the run backs nothing.
pw_add("prior-work: a builder spawn whose Prior work line names a pull request is refused when its --prior-work run holds stop words and one root the brief shares",
    "deny", PW_RULE, config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("stop-root-run"),
    **role_input("builder", "sonnet", PW_BUILD_STOP + "\n" + PW_PR))
# A transcript that exists and cannot be opened: the spawn is allowed, and the note (on stderr: an allow prints no reason on
# stdout) says the check failed open, unknown and not refused.
pw_add("prior-work: a builder spawn whose Prior work line names a pull request is allowed, with an unknown note, when its transcript cannot be opened",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("unreadable-file"), stderr_carries=("unknown, not refused",),
    **role_input("builder", "sonnet", PW_BUILD_PRUNE + "\n" + PW_PR))
pw_add("prior-work: a builder spawn whose none found for prune, stale is allowed, with an unknown note, when its transcript cannot be opened",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("unreadable-file"), stderr_carries=("unknown, not refused",),
    **role_input("builder", "sonnet", PW_BUILD_PRUNE + "\n" + PW_NONE_PRUNE_STALE))


# ---- cost (rule outcomes-mechanize-rules): an Agent builder spawn reads no transcript, since it needs no line, and starts one
# search process when its cwd is in a git repo (the stand-in search tool, reached through CLAUDE_PRIOR_HITS_TOOL). The probe
# is guard_probe in section 43860, the one home of the open and start counts. The control proves the probe sees a transcript
# read on a Workflow call's none, so the pin's zero is not vacuous. The pin runs in a fresh git repo: with no repo the guard
# starts no search, so a pin there would prove nothing about the search.
PW_CONTROL_LABEL = "prior-work: the probe sees the transcript open on a Workflow builder call whose none is searched"
PW_PIN_LABEL = ("prior-work: an Agent builder spawn in a git repo opens its transcript no times and starts one search "
                "process")
PW_PROBE_LABEL = "prior-work: the probe counts one child start for one child process"
PW_STUB_OUT = "sources searched: 9/9\nnone (total: 0)\nsources searched: 9/9\n0 hits in docs/decisions for prune stale\n"
PW_STUB = ("import sys\n"
           "with open(%r, 'a', encoding='utf-8') as handle:\n"
           "    handle.write('ran\\n')\n"
           "sys.stdout.write(%r)\n")


def pw_probe(prompt, transcript, cwd=None, env_extra=None):
    """(verdict, reason, opens, starts) of a builder spawn with `prompt`, whose transcript is `transcript`, in `cwd`."""
    return guard_probe("Agent", role_input("builder", "sonnet", prompt), transcript, config=ROLE_REAL_CFG, cwd=cwd,
                       env_extra=env_extra)


def pw_search_repo():
    """A fresh git repo in a fresh folder, and a stand-in search tool that counts its runs in that folder: (repo, tool, runs).
    The search is cached in the repo's git folder, so a repo of its own gives each probe a cold run."""
    folder = tempfile.mkdtemp(dir=ROOT)
    repo = os.path.join(folder, "pinrepo")
    os.makedirs(repo)
    subprocess.run(["git", "init", "-q", repo], check=True, capture_output=True)
    runs = os.path.join(folder, "searches.txt")
    tool = os.path.join(folder, "prior_hits_stub.py")
    write(tool, PW_STUB % (runs, PW_STUB_OUT))
    return repo, tool, runs


def pw_control_check():
    script = pw_workflow(role_input("builder", "sonnet", PW_BUILD + "\n" + PW_NONE_FOR))
    verdict, reason, opened, _ = guard_probe("Workflow", {"script": script}, pw_path("both"), config=ROLE_REAL_CFG)
    if verdict == "error":
        return False, "the guard run failed under the probe: %s" % reason
    if opened == 0:
        return False, ("a Workflow builder call whose none is searched opened its transcript 0 times, so the probe sees no "
                       "transcript read on the spawn side")
    return True, "a builder spawn whose none is searched opened its transcript %d time(s)" % opened


def pw_pin_check():
    """Cost pin: the Agent spawn, in a git repo, is allowed, opens its transcript no times, runs the stand-in search once and
    starts no other child process. The stand-in is the one start the search makes."""
    repo, tool, runs = pw_search_repo()
    verdict, reason, opened, started = pw_probe(PW_BUILD_PRUNE, pw_path("run-two-roots"), cwd=repo,
                                               env_extra={"CLAUDE_PRIOR_HITS_TOOL": tool})
    if verdict == "error":
        return False, "the guard run failed under the probe: %s" % reason
    if verdict != "allow":
        return False, "an Agent builder spawn with no Prior work line was not allowed: %s" % reason[:100]
    if opened != 0:
        return False, "an Agent builder spawn opened its transcript %d time(s), not 0" % opened
    searches = _probe_lines(runs)
    if searches != 1:
        return False, "an Agent builder spawn in a git repo ran the search %d time(s), not 1" % searches
    if started != 1:
        return False, "an Agent builder spawn in a git repo started %d child process(es), not 1 (the search)" % started
    return True, "an Agent builder spawn in a git repo opens its transcript no times and starts one search process"


def pw_probe_check():
    """The probe counts a child start: a starter that runs one child process shows one start, so the pin's zero is a count."""
    folder = tempfile.mkdtemp(dir=ROOT)
    starter = os.path.join(folder, "starter.py")
    with open(starter, "w", encoding="utf-8") as handle:
        handle.write("import subprocess, sys\nsubprocess.run([sys.executable, '-c', 'pass'])\n")
    log, starts = os.path.join(folder, "opens.txt"), os.path.join(folder, "starts.txt")
    done = subprocess.run([sys.executable, "-c", SC_READ_PROBE, starter, log, "unused.jsonl", starts],
                          capture_output=True, text=True, timeout=120)
    if done.returncode:
        return False, "the probe run failed: exit %d: %s" % (done.returncode, done.stderr.strip()[-200:])
    started = _probe_lines(starts)
    if started != 1:
        return False, "the probe counted %d child start(s) for one child process, not 1" % started
    return True, "the probe counts one child start for one child process"


LOG_FAMILY[PW_CONTROL_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((PW_CONTROL_LABEL, pw_control_check),)
LOG_FAMILY[PW_PIN_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((PW_PIN_LABEL, pw_pin_check),)
LOG_FAMILY[PW_PROBE_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((PW_PROBE_LABEL, pw_probe_check),)


# --------------------------------------------------------------------------- the simulator boot rules


ROUND_SONNET_ONE_POINTER = role_table("roundsonnetone", ROLE_TABLE_RULES + "\n" + ROUND_TABLE_HEAD + "| reviewer | 1 | sonnet | xhigh |\n")

ROUND_SONNET_ONE_CFG = role_config("roundsonnetone", ROUND_SONNET_ONE_POINTER)

ROUND_SONNET_ONE_HAIKU_THREE_POINTER = role_table("roundsonethreehaiku", ROLE_TABLE_RULES + "\n" + ROUND_TABLE_HEAD
                                                  + "| reviewer | 1 | sonnet | xhigh |\n| reviewer | 3 | haiku | xhigh |\n")

ROUND_SONNET_ONE_HAIKU_THREE_CFG = role_config("roundsonethreehaiku", ROUND_SONNET_ONE_HAIKU_THREE_POINTER)

ROUND_OPUS_ONE_POINTER = role_table("roundopusone", ROLE_TABLE_RULES + "\n" + ROUND_TABLE_HEAD + "| reviewer | 1 | opus | xhigh |\n")

ROUND_OPUS_ONE_CFG = role_config("roundopusone", ROUND_OPUS_ONE_POINTER)



role_model_allow("role-model: general-purpose with no model is allowed when the default is unset, its row fills sonnet",
          "general-purpose", None, "Find the file.", config=ROLE_UNPINNED_CFG, env=UNSET_DEFAULT)

role_model_allow("role-model: claude with no model is allowed when the default is unset, its row fills sonnet",
          "claude", None, "Find the file.", config=ROLE_UNPINNED_CFG, env=UNSET_DEFAULT)

role_model_allow("role-model: Explore with no model is allowed when the default is unset (its file pins haiku)",
           "Explore", None, "Audit the glossary for meaning drift.", env=UNSET_DEFAULT)

role_model_allow("role-model: general-purpose with no model is allowed when the default is unset (its file pins sonnet)",
           "general-purpose", None, "Find the file.", env=UNSET_DEFAULT)

role_model_allow("role-model: claude with no model is allowed when the default is unset (its file pins sonnet)",
           "claude", None, "Find the file.", env=UNSET_DEFAULT)

def review_log_guard_line():
    """The `Guard or check: yes` line merge/merge.py review_body writes for a guard or check change, read from the writer
    so this file holds no copy of the text."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("merge_tool_guard_line", os.path.join(REPO, "merge", "merge.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    body = module.review_body(1, "0" * 40, "normal", "yes", [], "zero")
    return next(line for line in body.splitlines() if line.startswith("Guard or check:"))

role_model_allow("role-model: no decision record, a reviewer round 1 on sonnet with the guard marker passes silently",
                 "reviewer", "sonnet", "Round 1 of 3. Check the guard diff.\n" + REVIEW_GUARD_MARKER, config=ROLE_MISSING_CFG)

add("prior-work: a record-writer spawn whose none found for its words is allowed when a --prior-work run, the pull-request listing and a branch search ran",
    "allow", config=ROLE_REAL_CFG, tool="Agent", transcript=pw_path("both-run"),
    **role_input("record-writer", "haiku", "Record the decision.\n" + PW_NONE_FOR))
















role_model_allow("role-model: round 1 row: a record whose reviewer round 1 row names sonnet lets a round 1 reviewer run sonnet",
                 "reviewer", "sonnet", "Check the diff for typos.", config=ROUND_SONNET_ONE_CFG)

role_model_allow("role-model: round 1 free: reviewer on sonnet on Round 3 of 3, with a sonnet round 1 row, is allowed",
                 "reviewer", "sonnet", "Round 3 of 3. Re-check the diff.", config=ROUND_SONNET_ONE_HAIKU_THREE_CFG)
# A row for a brief with no round line, set above the reviewer's role row, frees that brief, so the refusal names the test-author's note.
role_model_refuse("role-model: round 1 free: reviewer on an unranked model with a round 1 brief, and an opus round 1 row, is denied with the test-author note",
                  "reviewer", "claude-mystery-9", "Check the diff for typos.", config=ROUND_OPUS_ONE_CFG, carries=(TEST_AUTHOR_SENTENCE,))






role_model_allow("role-model: round 2 reviewer on sonnet with a guard or check yes line is allowed (round 2 keeps its sonnet row)",
                 "reviewer", "sonnet", "Round 2 of 3. Check the guard diff.\n" + GUARD_LINE_YES)

role_model_allow("role-model: fix verifier: reviewer on sonnet with a guard or check yes line on line two is allowed (the fix verifier row "
                 "is sonnet)", "reviewer", "sonnet", "Fix check. Confirm the fix to the named finding.\n" + GUARD_LINE_YES)

