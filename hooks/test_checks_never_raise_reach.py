#!/usr/bin/env python3
"""`--modules` in hooks/test_checks_never_raise.py selects every check that can use a named module.

A check can use the modules its module closes over: the module it sits in, each module that one imports or loads by a
literal name, and so on to the end of that closure. Every import counts wherever it stands in a file, in a body, a try
block, a table or a lambda. A load with a computed target (a name or a built path) can load any module, so its check is
selected for each one. A module that no check's closure holds still makes the run whole.

Each fixture case builds a hooks folder of fx_* modules and asks `select_checks` which checks a named module selects. The
real cases read hooks/ as the run does. The reach cases call only names the suite had before the reach change, so they also run
against main's suite, and fail there by assert. The shard cases pin the suite's NEVER_RAISE_SHARD switch.

Run from the repository root:

    python3 hooks/test_checks_never_raise_reach.py
"""

import contextlib
import io
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_checks_never_raise as suite  # noqa: E402  the suite whose --modules selection these cases pin

# Each check sits in its own small module, so one check's closure does not hold another check's imports.
FIXTURE = {
    "fx_callee.py": "import fx_target\nLIMIT = 3\n\n\ndef helper():\n    return LIMIT + fx_target.target()\n",
    "fx_target.py": "def target():\n    return 2\n",
    "fx_lone.py": "def lone():\n    return 3\n",   # no check's closure holds it: the run stays whole
    "fx_plain.py": "def unrelated():\n    return 1\n",
    "fx_direct.py": "import fx_callee\n\n\ndef direct_user():\n    return fx_callee.helper()\n",
    "fx_value.py": "import fx_callee\n\n\ndef by_value():\n    fn = fx_callee.helper\n    return fn\n",
    "fx_const.py": "import fx_callee\n\n\ndef reads_constant():\n    return fx_callee.LIMIT\n",
    "fx_imports.py": "def imports_only():\n    import fx_target  # noqa: F401  imported in the body, never read\n    return 1\n",
    "fx_loads.py": "import importlib\n\n\ndef loads_by_name():\n    return importlib.import_module(\"fx_callee\")\n",
    "fx_path.py": ("import importlib.util\n\n\ndef loads_by_path():\n"
                   "    return importlib.util.spec_from_file_location(\"fx_target\", \"fx_target.py\")\n"),
    "fx_dynamic.py": "import importlib\n\n\ndef loads_dynamic(name):\n    return importlib.import_module(name)\n",
    "fx_dynpath.py": ("import importlib.util\n\n\ndef loads_by_path_dynamic(path):\n"
                      "    return importlib.util.spec_from_file_location(\"fx_target\", path)\n"),
    "fx_built.py": ("import importlib.util\n\n\ndef loads_built(name):\n"
                    "    return importlib.util.spec_from_file_location(\"fx_target\", name + \".py\")\n"),
    "fx_redefine.py": "try:\n    from fx_callee import LIMIT\nexcept ImportError:\n    LIMIT = 0\n",
    "fx_reader.py": "import fx_redefine\n\n\ndef reads_redefined():\n    return fx_redefine.LIMIT\n",
    "fx_table.py": "from fx_callee import helper\n\nTABLE = {\"k\": lambda: helper()}\n",
    "fx_table_check.py": "import fx_table\n\n\ndef reads_lambda_table(key):\n    return fx_table.TABLE[key]()\n",
}
FIXTURE_CHECKS = {
    ("fx_direct", "direct_user"), ("fx_value", "by_value"), ("fx_const", "reads_constant"),
    ("fx_imports", "imports_only"), ("fx_loads", "loads_by_name"), ("fx_path", "loads_by_path"),
    ("fx_dynamic", "loads_dynamic"), ("fx_dynpath", "loads_by_path_dynamic"), ("fx_built", "loads_built"),
    ("fx_reader", "reads_redefined"), ("fx_table_check", "reads_lambda_table"), ("fx_plain", "unrelated"),
}
# the five checks that reach an importlib load of feedback_guard (reread_check.inbox_closed); judge and
# answered_claims.answered_claim_hit were already selected
FEEDBACK_GUARD_LOADERS = (
    "guard.judge_inline_lines", "guard.judge_shell", "guard_handoff.handoff_shell_judge",
    "guard_handoff.judge_handoff_write", "reread_check.gather_proofs",
)


@contextlib.contextmanager
def fixture_hooks():
    """Point the suite at a hooks folder that holds FIXTURE, for the body of the with. The folder is in the run folder."""
    folder = os.path.join(suite.RUN, "fixture", "hooks")
    os.makedirs(folder, exist_ok=True)
    for name, text in FIXTURE.items():
        with open(os.path.join(folder, name), "w", encoding="utf-8") as handle:
            handle.write(text)
    saved = suite.HERE, suite.HOOK_MODULES
    suite.HERE, suite.HOOK_MODULES = folder, frozenset(name[:-3] for name in FIXTURE)
    try:
        yield
    finally:
        suite.HERE, suite.HOOK_MODULES = saved


def fixture_problems(stem, must=(), must_not=()):
    """[problem] for the fixture module `stem`: the run is narrowed, each name in `must` is selected and each in `must_not`
    is not. A whole run is the one problem, since a whole run selects every name."""
    with fixture_hooks():
        chosen, why = suite.select_checks(FIXTURE_CHECKS, ["hooks/%s.py" % stem])
    if why is not None:
        return ["%s is taken as a whole run (%s), so no narrowed selection is read" % (stem, why)]
    names = {name for _, name in chosen}
    problems = ["%s does not select fx.%s" % (stem, name) for name in must if name not in names]
    problems += ["%s selects fx.%s, which it does not use" % (stem, name) for name in must_not if name in names]
    return problems


def real_problems(path, key):
    """[problem] for the real check `key` when `path` is named: the check is in the dispatch and a narrowed run selects it."""
    every = suite.dispatch()[0] | {(suite.GUARD, "judge")}
    if key not in every:
        return ["%s is no check in the dispatch, so the %s proof has no subject" % (suite.label_of(key), path)]
    chosen, why = suite.select_checks(every, [path])
    if why is not None:
        return ["%s is taken as a whole run (%s)" % (path, why)]
    return [] if key in chosen else ["%s does not select %s" % (path, suite.label_of(key))]


def case_call_selects_check_and_its_chain():
    """A check that calls a module's function, directly or through a value, is selected for that module and for each module
    the module imports: fx_callee imports fx_target, so both checks are selected for fx_target too."""
    return (fixture_problems("fx_callee", must=("by_value", "direct_user"))
            + fixture_problems("fx_target", must=("by_value", "direct_user")))


def case_constant_use_selects_check():
    """A check that only reads a module's constant is selected for that module."""
    return fixture_problems("fx_callee", must=("reads_constant",))


def case_import_only_selects_check():
    """A check whose module imports another, and never reads it, is selected for that module."""
    return fixture_problems("fx_target", must=("imports_only",))


def case_literal_load_follows_its_imports():
    """F5: a check that loads a module by a literal name is selected for that module and, through the imports of that module,
    for each module it imports. loads_by_name loads fx_callee, and fx_callee imports fx_target, so fx_target selects it too.
    A literal file path names only its own module."""
    return (fixture_problems("fx_callee", must=("loads_by_name",))
            + fixture_problems("fx_target", must=("loads_by_name", "loads_by_path")))


def case_built_file_path_selects_every_module():
    """F7: a file loader whose path is built (`name + ".py"`) has no literal target, so its check is selected for every named
    module. fx_plain is reached by no literal load, so only a dynamic check can select it."""
    return (fixture_problems("fx_callee", must=("loads_built",))
            + fixture_problems("fx_plain", must=("loads_built",), must_not=("direct_user", "loads_by_name")))


def case_dynamic_load_selects_every_module():
    """A check with a load that has no literal target, a name or a file path, is selected for every named module."""
    return (fixture_problems("fx_callee", must=("loads_dynamic", "loads_by_path_dynamic"))
            + fixture_problems("fx_plain", must=("loads_dynamic", "loads_by_path_dynamic")))


def case_redefined_import_is_followed():
    """F6: a module that imports a name in a try block and redefines it in an except branch still imports the module the
    try block names. reads_redefined reads fx_redefine, whose try block imports fx_callee, so reads_redefined is selected
    for fx_callee, and for fx_target through fx_callee's imports."""
    return (fixture_problems("fx_callee", must=("reads_redefined",))
            + fixture_problems("fx_target", must=("reads_redefined",)))


def case_table_lambda_import_is_followed():
    """F7: a module table holds a lambda that calls a function the module imports. The import counts wherever it stands,
    so reads_lambda_table is selected for fx_callee, the module the lambda calls into, and for fx_target."""
    return (fixture_problems("fx_callee", must=("reads_lambda_table",))
            + fixture_problems("fx_target", must=("reads_lambda_table",)))


def case_unrelated_checks_not_selected():
    """Green control: a check whose closure holds no named module is not selected for that module. unrelated's closure is
    fx_plain alone, and the literal-load checks reach only their own chains, so each stays out of the other's module."""
    return (fixture_problems("fx_callee", must=("direct_user",), must_not=("unrelated", "imports_only", "loads_by_path"))
            + fixture_problems("fx_plain", must=("unrelated",), must_not=(
                "direct_user", "by_value", "loads_by_name", "imports_only", "loads_by_path", "reads_redefined",
                "reads_lambda_table")))


def case_unreached_module_is_whole_run():
    """Green control: a module no check's closure holds makes the run whole, even with a dynamic load in the checks."""
    with fixture_hooks():
        _, why = suite.select_checks(FIXTURE_CHECKS, ["hooks/fx_lone.py"])
    return [] if why == "no check reaches fx_lone" else ["fx_lone is not taken as a whole run with the reason "
                                                        "'no check reaches fx_lone' (got %r)" % (why,)]


def case_feedback_guard_selects_its_loaders():
    """The five checks that load feedback_guard through importlib run when feedback_guard is named."""
    every = suite.dispatch()[0] | {(suite.GUARD, "judge")}
    chosen, why = suite.select_checks(every, ["hooks/feedback_guard.py"])
    if why is not None:
        return ["feedback_guard is taken as a whole run (%s)" % why]
    labels = {suite.label_of(key) for key in chosen}
    return ["feedback_guard does not select %s" % label for label in FEEDBACK_GUARD_LOADERS if label not in labels]


def case_shared_names_selects_subject_state():
    """A check that reads a module-level table of guard_core's functions is selected for the module one of them uses:
    subject_state reads SUBJECT_READS, whose worktree-remove value reaches shared_names."""
    return real_problems("hooks/shared_names.py", ("guard_shared_tree", "subject_state"))


def case_background_work_selects_through_literal_load():
    """F5, real: guard_stream.background_work_running loads stall_watch by a literal name. stall_watch imports shared_names
    and merge_options, so the check is selected for each of them and for guard_env."""
    key = ("guard_stream", "background_work_running")
    return [problem for path in ("hooks/shared_names.py", "hooks/merge_options.py", "hooks/guard_env.py")
            for problem in real_problems(path, key)]


def case_readonly_agent_selects_for_agent_brief():
    """F6, real: guard_brief imports READ_ONLY from agent_brief and redefines it in an except branch, so guard.readonly_agent
    uses agent_brief."""
    return real_problems("hooks/agent_brief.py", ("guard", "readonly_agent"))


@contextlib.contextmanager
def shard_env(value):
    """Set NEVER_RAISE_SHARD to `value` ("" unsets it) for the body of the with."""
    before = os.environ.pop("NEVER_RAISE_SHARD", None)
    if value:
        os.environ["NEVER_RAISE_SHARD"] = value
    try:
        yield
    finally:
        os.environ.pop("NEVER_RAISE_SHARD", None)
        if before is not None:
            os.environ["NEVER_RAISE_SHARD"] = before


def called_inputs(value, names, count):
    """{check name: the texts run_checks calls it with, in order} under the shard `value`, for one recording check per name."""
    seen = {name: [] for name in names}

    def recorder(name):
        def record(text):
            seen[name].append(text)
        return record

    with shard_env(value):
        suite.run_checks([(name, recorder(name), "direct") for name in names], count, ["Bash", "Agent"])
    return seen


def case_two_shards_split_every_input():
    """Shards 1/2 and 2/2 are disjoint, together hold every input of every check, and each holds some. A shard calls a check with
    the inputs the full run draws at its indexes, whichever checks ran before it."""
    names, count = ("fx first", "fx second"), 41
    full = called_inputs("", names, count)
    if any(len(full[name]) != count + len(suite.EDGE) for name in names):
        return ["scope: the unsharded run does not call each check with every input"]
    problems = []
    for at, value in enumerate(("1/2", "2/2")):
        for order in (names, names[::-1]):
            got = called_inputs(value, order, count)
            problems += ["shard %s, checks %s: %s is not called with every 2nd input from index %d (%d inputs, want %d)"
                         % (value, ", ".join(order), name, at, len(got[name]), len(full[name][at::2]))
                         for name in names if not got[name] or got[name] != full[name][at::2]]
    return problems


def main_under(value):
    """(what suite.main() did, its stderr) under the shard `value`. The self-test is stubbed to fail, so main stops after its
    first step and fuzzes nothing."""
    saved = suite.self_test
    suite.self_test = lambda: False
    err = io.StringIO()
    try:
        with shard_env(value), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            try:
                did = "ran, exit %r" % suite.main()
            except SystemExit as exc:
                did = "stopped: %s" % exc
    finally:
        suite.self_test = saved
    return did, err.getvalue()


def case_main_counts_its_shard_and_stops_on_a_bad_value():
    """main() says on stderr how many inputs its shard runs, and a value that names no shard stops it, naming the variable."""
    problems = []
    did, err = main_under("2/2")
    total = suite.COUNT + len(suite.EDGE)
    if "NEVER_RAISE_SHARD=2/2: %d of %d inputs" % (total // 2, total) not in err:
        problems.append("main() under NEVER_RAISE_SHARD=2/2 prints no count of its inputs on stderr: %r" % err[-200:])
    did, _ = main_under("3/2")
    if not (did.startswith("stopped: ") and "NEVER_RAISE_SHARD" in did):
        problems.append("main() under NEVER_RAISE_SHARD=3/2 did not stop and name the variable: it %s" % did)
    return problems


CASES = (
    case_call_selects_check_and_its_chain,
    case_constant_use_selects_check,
    case_import_only_selects_check,
    case_literal_load_follows_its_imports,
    case_built_file_path_selects_every_module,
    case_dynamic_load_selects_every_module,
    case_redefined_import_is_followed,
    case_table_lambda_import_is_followed,
    case_unrelated_checks_not_selected,
    case_unreached_module_is_whole_run,
    case_feedback_guard_selects_its_loaders,
    case_shared_names_selects_subject_state,
    case_background_work_selects_through_literal_load,
    case_readonly_agent_selects_for_agent_brief,
    case_two_shards_split_every_input,
    case_main_counts_its_shard_and_stops_on_a_bad_value,   # last: main() removes the run folder when it ends
)


def main():
    failing = []
    try:
        for case in CASES:
            for problem in case():
                failing.append("%s: %s" % (case.__name__, problem))
    finally:
        shutil.rmtree(suite.RUN, ignore_errors=True)
    for problem in failing:
        print("FAIL reach: %s" % problem)
    print("reach cases: %s (%d cases)" % ("FAILED" if failing else "ok", len(CASES)))
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())
