# Lane `lane/suites-run-cases`: a child repo's test file that runs no case is found

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: today's origin/main.

**Why.** Decision zero-cases-fail: a suite that runs zero cases fails. In claude-settings lint/check_suites_have_main.py holds it. No strict row reads a child repo for it, so a child's tests/test_x.py with a TestCase and no `unittest.main()` exits 0 with nothing run. The owner, 14:57 CST Dec 26, 2026, on the list of such holes: "ull already have my approval to tackle that full list + mechanically resolving it so things dont ever fall out of compliance". The list, with evidence and one refuter's reading per hole: /tmp/claude-0/s/536499221305/scratchpad/qs/unchecked-list.md. Read holes 34, 16 and 92 there (one hole, three readers).

**The work.**
1. A strict group in lint/compliance_probes.py that calls the parent check's own function (lint/check_suites_have_main.py, which already takes `--root`) on the child's whole tracked tree. No second reader.
2. Mend the check where the list says it is blind, for the parent repo too: it reads `test_*.py` only, not `*_test.py`; and it sees a TestCase only when a base name ends in `TestCase`, so a class built on a shared base from a helper file is missed.
3. **The false alarm to avoid.** degen's tests/server files hold no `unittest.main`, and its Makefile runs tests/run.py, which fails a module that loads no test. pytest and `python -m unittest` load files too. A file that its repo runs only through such a runner is no breach. Find an honest way to tell the two apart from tracked files: how does the repo start this file (its commands in workflows, Makefile, package.json, .github/stamp.json, scripts)? A file started directly by `python <file>` with no main is a gap. A file that only a loader starts is in shape, where the loader fails on zero tests. What cannot be told is unknown, with the edit that clears it. If this cannot be read without mostly false alarms, say so in the plan: then the row stays a hand row, and only point 2 and the hand row land.
4. JS, TS and Swift suites: say in the plan what each runner does with zero cases by default (node --test, vitest, playwright, swift test) and whether a repo's own flags turn that off (`--pass-with-no-tests`, `passWithNoTests`). A flag that lets zero cases pass is a gap, if it can be read plainly.

**Judge the real hits by hand before the row blocks:** the six child clones named in common.md, each hit with its judgement.

**Files.** lint/check_suites_have_main.py with its suite, one new function and one line each in `GROUPS`, the docstring list and the usage of lint/compliance_probes.py, touching no neighbour line. New probe cases stand in their own test class. Hands off every other probe function: other sessions and lanes edit them now.

**Records.** Decision zero-cases-fail (it names no child repo today) and the group table of skill compliance-check, in place.

**Cost.** One read of tracked files inside the strict run: no network, no test run.

**Done when:** each breach above is red first; controls pass: a file with main, a helper with no TestCase, a file that only a loader runs, an abstract base class; the group runs on the six child clones and the report lists each hit with its judgement; the parent repo's own run of the check stays green.
