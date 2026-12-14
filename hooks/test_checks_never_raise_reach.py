#!/usr/bin/env python3
"""`--modules` in hooks/test_checks_never_raise.py selects every check that can use a named module.

A check can use a module by a value, by a constant, by an import in its body or by a load with a literal name. A check with
a load that has no literal target can use any module, so it is selected for each one. A module that no check reaches by
proof still makes the run whole.

Each fixture case builds a hooks folder of fx_* modules and asks `select_checks` which checks a named module selects. The
real case reads hooks/ as the run does. The cases call only names the suite had before the reach change, so they also run
against main's suite, and fail there by assert.

Run from the repository root:

    python3 hooks/test_checks_never_raise_reach.py
"""

import contextlib
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_checks_never_raise as suite  # noqa: E402  the suite whose --modules selection these cases pin

FIXTURE_CALLER = """import fx_callee
import fx_target
from fx_callee import helper


def direct_user():
    return fx_callee.helper()


def calls_target():
    return fx_target.target()


def by_value():
    fn = fx_callee.helper
    return fn


def reads_constant():
    return fx_callee.LIMIT


def imports_only():
    import fx_target  # noqa: F401  imported in the body, never read
    return 1


def loads_by_name():
    import importlib
    return importlib.import_module("fx_target")


def loads_dynamic(name):
    import importlib
    return importlib.import_module(name)


TABLE = {"k": helper}


def reads_table(key):
    return TABLE[key]()


def loads_by_path():
    import importlib.util
    return importlib.util.spec_from_file_location("fx_target", "fx_target.py")


def loads_by_path_dynamic(path):
    import importlib.util
    return importlib.util.spec_from_file_location("fx_target", path)


def unrelated():
    return 1
"""
FIXTURE = {
    "fx_caller.py": FIXTURE_CALLER,
    "fx_callee.py": "import fx_target\nLIMIT = 3\n\n\ndef helper():\n    return LIMIT + fx_target.target()\n",
    "fx_target.py": "def target():\n    return 2\n",
    "fx_lone.py": "def lone():\n    return 3\n",   # no check reaches it: the run stays whole
}
FIXTURE_CHECKS = {("fx_caller", name) for name in (
    "direct_user", "calls_target", "by_value", "reads_constant", "imports_only", "loads_by_name", "loads_dynamic",
    "loads_by_path", "loads_by_path_dynamic", "reads_table", "unrelated")}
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
    problems = ["%s does not select fx_caller.%s" % (stem, name) for name in must if name not in names]
    problems += ["%s selects fx_caller.%s, which it does not use" % (stem, name) for name in must_not if name in names]
    return problems


def case_value_use_selects_check():
    """A check that calls a module's function through a value is selected for that module, and for each module that
    function reaches: fx_callee.helper loads fx_target, so by_value is selected for fx_target too. A check that reads a
    module-level table of functions reaches each function the table holds, so reads_table is selected for fx_target."""
    return (fixture_problems("fx_callee", must=("by_value", "direct_user"))
            + fixture_problems("fx_target", must=("by_value", "reads_table")))


def case_constant_use_selects_check():
    """A check that only reads a module's constant is selected for that module."""
    return fixture_problems("fx_callee", must=("reads_constant",))


def case_import_only_selects_check():
    """A check that imports a module in its body, and never reads it, is selected for that module."""
    return fixture_problems("fx_target", must=("imports_only", "calls_target"))


def case_literal_load_selects_check():
    """A check that loads a module by a literal name, or by a literal file path, is selected for that module."""
    return fixture_problems("fx_target", must=("loads_by_name", "loads_by_path"))


def case_dynamic_load_selects_every_module():
    """A check with a load that has no literal target, a name or a file path, is selected for every named module."""
    return fixture_problems("fx_callee", must=("loads_dynamic", "loads_by_path_dynamic"))


def case_unrelated_checks_not_selected():
    """Green control: a check that uses no named module is not selected, and a direct call still selects its check. A load
    by a literal path names only its module, so fx_callee does not select it."""
    return fixture_problems("fx_callee", must=("direct_user",), must_not=("unrelated", "imports_only", "loads_by_name",
                                                                             "calls_target", "loads_by_path"))


def case_unreached_module_is_whole_run():
    """Green control: a module no check reaches by proof makes the run whole, even with a dynamic load in the checks."""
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
    every = suite.dispatch()[0] | {(suite.GUARD, "judge")}
    key = ("guard_shared_tree", "subject_state")
    if key not in every:
        return ["guard_shared_tree.subject_state is no check in the dispatch, so the shared_names proof has no subject"]
    chosen, why = suite.select_checks(every, ["hooks/shared_names.py"])
    if why is not None:
        return ["hooks/shared_names.py is taken as a whole run (%s)" % why]
    return [] if key in chosen else ["hooks/shared_names.py does not select guard_shared_tree.subject_state"]


CASES = (
    case_value_use_selects_check,
    case_constant_use_selects_check,
    case_import_only_selects_check,
    case_literal_load_selects_check,
    case_dynamic_load_selects_every_module,
    case_unrelated_checks_not_selected,
    case_unreached_module_is_whole_run,
    case_feedback_guard_selects_its_loaders,
    case_shared_names_selects_subject_state,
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
