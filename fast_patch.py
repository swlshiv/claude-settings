"""Probe only: make a one-case run of the four slow guard suites run just its case. Args: a subset of arm, runner, wave, judge."""
import sys

EDITS = {
    "arm": [("hooks/test_guard.py",
             "    problems = macos_arm_problems() if not os.environ.get(\"GUARD_SECTION_DIR\") else []",
             "    problems = macos_arm_problems() if not (os.environ.get(\"GUARD_SECTION_DIR\") or os.environ.get(\"MUTATE_ONLY\")) else []")],
    "runner": [("hooks/case_runner_test.py",
                "    failed = skipped = 0\n    for fn in cases:\n",
                "    failed = skipped = 0\n    import os\n    only = os.environ.get(\"MUTATE_ONLY\")\n    if only:\n"
                "        cases = [fn for fn in cases if only in (fn.__doc__ or fn.__name__)] or cases\n    for fn in cases:\n")],
    "wave": [("hooks/test_handoff_wave2.py",
              "    print(\"case: %s\" % case.__name__, flush=True)\n    case()\n",
              "    import inspect\n    only = os.environ.get(\"MUTATE_ONLY\")\n    if only:\n"
              "        holders = [n for n, f in globals().items() if n.startswith(\"case_\") and callable(f) and only in inspect.getsource(f)]\n"
              "        if holders and case.__name__ not in holders:\n            return\n"
              "    print(\"case: %s\" % case.__name__, flush=True)\n    case()\n")],
    "judge": [("hooks/test_call_judge.py",
               "def main():\n    for case in (case_agent_refusal,",
               "def named(cases):\n    import inspect\n    only = os.environ.get(\"MUTATE_ONLY\")\n"
               "    return [c for c in cases if only in inspect.getsource(c)] or cases if only else cases\n\n\n"
               "def main():\n    for case in named((case_agent_refusal,"),
              ("hooks/test_call_judge.py", "case_judge_call_unknown_row_raises):\n", "case_judge_call_unknown_row_raises)):\n"),
              ("hooks/test_call_judge.py", "    if not cost_probe.run_class(CostTests):\n",
               "    if not os.environ.get(\"MUTATE_ONLY\") and not cost_probe.run_class(CostTests):\n")],
}
for name in sys.argv[1:]:
    for path, old, new in EDITS[name]:
        with open(path, encoding="utf-8", newline="") as handle:
            text = handle.read()
        assert text.count(old) == 1, (name, path, text.count(old))
        with open(path, "w", encoding="utf-8", newline="") as handle:
            handle.write(text.replace(old, new))
        print("patched", name, path)
