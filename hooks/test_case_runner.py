#!/usr/bin/env python3
"""Cases for run_cases in hooks/case_runner_test.py: a run with no cases must fail, and a run whose
cases all skip must pass.

A suite that loses every case must not read as a pass. Today run_cases returns 0 for an empty list.
The control is a run whose cases all raise Skip: each prints SKIP and the run exits 0, as it always has.
"""
import contextlib
import io
import os
import subprocess
import sys
from unittest import mock

HERE = os.path.dirname(os.path.realpath(__file__))

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from case_runner_test import Skip, run_cases  # noqa: E402  the one case runner (hooks/case_runner_test.py)


def expect(cond, message):
    return [] if cond else [message]


def run_quiet(cases, only=None):
    """Run run_cases with its output held back, under MUTATE_ONLY=`only` (unset for None, whatever the caller's
    environment holds). Returns (exit code, printed text)."""
    out = io.StringIO()
    with mock.patch.dict(os.environ, {} if only is None else {"MUTATE_ONLY": only}), contextlib.redirect_stdout(out):
        if only is None:
            os.environ.pop("MUTATE_ONLY", None)
        code = run_cases(cases)
    return code, out.getvalue()


def zero_cases_exit_one():
    """run_cases with no cases exits 1"""
    code, _ = run_quiet([])
    return expect(code == 1, f"run_cases([]) returned {code}, want 1: a run with no cases must fail")


def zero_cases_says_none_ran():
    """run_cases with no cases prints a line saying no cases ran"""
    _, text = run_quiet([])
    return expect("no cases ran" in text, f"run_cases([]) printed no line saying 'no cases ran': {text.strip()!r}")


def all_skipped_exit_zero():
    """run_cases whose cases all skip exits 0"""
    def skip_one():
        """skip one"""
        raise Skip("needs another platform")

    def skip_two():
        """skip two"""
        raise Skip("needs another platform")

    def skip_three():
        """skip three"""
        raise Skip("needs another platform")

    code, _ = run_quiet([skip_one, skip_two, skip_three])
    return expect(code == 0, f"run_cases of three skipped cases returned {code}, want 0: a skip never fails the run")


RAN = []


def filter_alpha():
    """the alpha case"""
    RAN.append("alpha")
    return []


def filter_beta():
    """the beta case"""
    label = "beta"
    RAN.append(label)
    return [] if label else ["explore: %s is not vetoed by any row" % label]


def filter_gamma():
    """the gamma case"""
    RAN.append("gamma")
    return [] if RAN else ["the gamma case holds a long literal line"]


FILTER_CASES = [filter_alpha, filter_beta, filter_gamma]


def ran_under(only):
    """The fixture cases that run_cases runs under MUTATE_ONLY=`only`."""
    del RAN[:]
    run_quiet(FILTER_CASES, only)
    return list(RAN)


def wants(only, names, why):
    got = ran_under(only)
    return expect(got == names, f"under MUTATE_ONLY={only!r} run_cases ran {got}, want {names}: {why}")


def filter_picks_a_literal_name():
    """MUTATE_ONLY picks the case that holds the name as a literal"""
    return wants("the alpha case", ["alpha"], "only the case that holds the name")


def filter_picks_by_a_template():
    """MUTATE_ONLY picks the case that builds the name from a template"""
    return wants("explore: opus is not vetoed by any row", ["beta"], "only the case whose template can print it")


def filter_picks_by_a_fragment():
    """MUTATE_ONLY picks the case that holds the text as a fragment of a literal"""
    return wants("holds a long literal", ["gamma"], "only the case whose literal holds the text")


def filter_runs_all_when_none_fits():
    """control: a MUTATE_ONLY that no case holds runs every case"""
    return wants("no case says this anywhere", ["alpha", "beta", "gamma"], "a name nobody holds must not empty the run")


def filter_runs_all_when_unset():
    """control: with MUTATE_ONLY unset every case runs"""
    return wants(None, ["alpha", "beta", "gamma"], "no filter")


def child(code, only):
    """Run `code` in a python child with hooks/ on its path, under MUTATE_ONLY=`only`. Returns (stdout, stderr)."""
    env = dict(os.environ, MUTATE_ONLY=only)
    done = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, %r)\n" % HERE + code],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    return done.stdout, done.stderr


def wave2_run_case_skips_a_case_that_cannot_hold_the_name():
    """test_handoff_wave2.run_case runs a case only when it may hold the MUTATE_ONLY name"""
    code = ("import shutil, test_handoff_wave2 as w\n"
            "try:\n    w.run_case(w.case_size_limit_constant_is_10000_tokens)\n"
            "finally:\n    shutil.rmtree(w.RUN_FOLDER, ignore_errors=True)\n")
    held, held_err = child(code, "case_size_limit_constant_is_10000_tokens")
    out, err = child(code, "a lowercase `audit:` first line is not the marker")
    return (expect("case: case_size_limit" in held, f"control: the named case did not run: {held!r} {held_err[-300:]!r}")
            + expect("case: case_size_limit" not in out and "Traceback" not in err,
                     f"a case that cannot hold the name ran: {out[:300]!r} {err[-300:]!r}"))


def call_judge_main_runs_only_the_cases_that_hold_the_name():
    """test_call_judge.main under MUTATE_ONLY runs only the cases that may hold the name, and no CostTests"""
    out, err = child("import test_call_judge as j\nsys.exit(j.main())\n", "a builder spawn makes 0 model calls")
    return (expect("spawn scope: a builder spawn makes 0 model calls" in out,
                   f"control: the named check did not print: {out[-300:]!r} {err[-300:]!r}")
            + expect("agent: a flagged spawn is denied" not in out, "a case that cannot hold the name ran")
            + expect("Ran " not in err, "CostTests ran under a case filter"))


def each_required_name_picks_a_few_cases():
    """each required name of the audit, stall and calljudge mutants picks 1 to 5 case functions"""
    import importlib
    import shutil
    import case_runner_test
    import mutate_guard
    tables = {"audit": "test_handoff_wave2", "stall": "test_stall_watch_stop", "calljudge": "test_call_judge"}
    problems = []
    for target, name in tables.items():
        suite = importlib.import_module(name)
        cases = getattr(suite, "CASES", None) or [fn for key, fn in vars(suite).items()
                                                  if key.startswith("case_") and callable(fn)]
        names = {mutate_guard.mutation_parts(e)[4] for e in mutate_guard.MUTATIONS
                 if mutate_guard.mutation_parts(e)[3] == target}
        problems += expect(bool(names and cases), f"{target}: {len(names)} required names and {len(cases)} cases read")
        for required in sorted(names):
            picked = [fn.__name__ for fn in cases if case_runner_test.may_hold(fn, required)]
            problems += expect(1 <= len(picked) <= 5, f"{target}: {required!r} picks {len(picked)}: {picked[:8]}")
        if target == "audit":
            shutil.rmtree(suite.RUN_FOLDER, ignore_errors=True)  # its __main__ removes it, and an import does not
    return problems


CASES = [each_required_name_picks_a_few_cases, zero_cases_exit_one, zero_cases_says_none_ran, all_skipped_exit_zero,
         filter_picks_a_literal_name, filter_picks_by_a_template, filter_picks_by_a_fragment,
         filter_runs_all_when_none_fits, filter_runs_all_when_unset,
         wave2_run_case_skips_a_case_that_cannot_hold_the_name,
         call_judge_main_runs_only_the_cases_that_hold_the_name]


if __name__ == "__main__":
    sys.exit(run_cases(CASES))
