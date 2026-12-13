# Mutant rows for the agent-full-lint rule's LONG suite table (hooks/guard_stream.py: LONG_SUITE_SECONDS, LONG_GUARD_FAMILIES and
# _long_suites, which reads .github/scripts/suite-seconds.json; decision lanes-run-no-full-ci-job). Each row names the subprocess
# case that kills it. An in-process log check imports the checkout's guard_stream, not the copy under test, so it cannot kill
# a guard mutant and is not named here.
# Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("agent-full-lint: the bound is 600 s, so a whole run of a 267 s file is allowed to an agent",
     'LONG_SUITE_SECONDS = 60',
     'LONG_SUITE_SECONDS = 600',
     "guard", "a whole-file run of lint/test_ci_job.py by python3 from an agent is refused"),
    ("agent-full-lint: no family is long, so GUARD_FAMILY=fixtureless alone is a narrowing and is allowed",
     'LONG_GUARD_FAMILIES = ("fixtureless",)',
     'LONG_GUARD_FAMILIES = ("fixtureless-none",)',
     "guard", "GUARD_FAMILY=fixtureless alone from an agent is refused"),
    ("agent-full-lint: the table reader keeps no row over the bound, so no long file is refused",
     'if row["s"] > LONG_SUITE_SECONDS}',
     'if row["s"] < 0}',
     "guard", "a whole-file run of lint/test_ci_job.py by python3 from an agent is refused"),
    ("agent-full-lint: no flag is read, so --starts, --name, --exit-cases and --test-name-pattern narrow nothing and are refused",
     'flags = (row or {}).get("flags", ())',
     'flags = ()',
     "guard", "a run of hooks/test_wrappers.py with --starts from an agent is allowed"),
    ("agent-full-lint: a dotted unittest class is read as the whole file, so python3 -m unittest with a class is refused",
     'narrowed or k < len(parts)',
     'narrowed',
     "guard", "a dotted class of lint/test_ci_job.py by python3 -m unittest from an agent is allowed"),
    ("agent-full-lint: a pytest node id is read as the whole file, so pytest file::test is refused",
     'runs.append((text.split("::")[0], where, True))',
     'runs.append((text.split("::")[0], where, False))',
     "guard", "a node-id of lint/test_ci_job.py by pytest from an agent is allowed"),
    ("agent-full-lint: pytest -k is read as no narrowing, so pytest file -k is refused",
     'narrowed = narrowed or token.startswith("-k") or token in RUNNER_NO_CASE_FLAGS',
     'narrowed = narrowed or token in RUNNER_NO_CASE_FLAGS',
     "guard", "a -k run of lint/test_ci_job.py by pytest from an agent is allowed"),
    ("agent-full-lint: a red-run wrapper keeps two words of its command, so the class it runs is dropped and the run is refused",
     'tokens = tokens[tokens.index("--", index) + 1:]',
     'tokens = tokens[tokens.index("--", index) + 1:][:2]',
     "guard", "a run of lint/test_ci_job.py with a class under red-run from an agent is allowed"),
    ("agent-full-lint: a value flag with no value after it is read as a narrowing, so a trailing --name runs narrowed and is allowed",
     'if token in two_word and at + 1 < len(tokens) and tokens[at + 1] and not redirect_width(tokens, at + 1):',
     'if token in two_word:',
     "guard", "a whole-file run of hooks/test_wrappers.py with --name as the last word from an agent is refused"),
]
