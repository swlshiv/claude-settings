# Lane `lane/mutant-edits-the-source`: a planted fault is one edit in the original text

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Then read lanes/banchi-report-suites.md in the same scratchpad: part B of the plan is this lane, and the refuter's changes 5, 6 and 7 win over it. Part A (banchi's split) is not in this lane.

**Why.** hooks/mutate_shared.py writes each changed Python file through `ast.unparse`, also for the run on clean source. The copy has no comments and other quotes. A suite that reads product source as text then fails on clean source, and is thrown out as a killer. In swlshiv/banchi that broke two sound suites in 22 of 35 report runs, and their time was wasted. The score is then wrong too: a fault that such a suite would kill reads as a survivor.

**The work.** Part B1 to B4 of the plan, with these changes:
1. A site whose edit does not parse to the wanted tree falls back, for that one site, to a reprint of the site alone. It never raises for the whole file. A case: one site that cannot be placed, beside good sites, still gives the good mutants and an OK row.
2. The words that this change makes false are corrected in the same branch: the comment at hooks/mutate_guard.py near :4386, the `--tests-for` bullet of decision mutation-report-scores-suites, its sentence "A changed `t7_store_and_seams.py` still runs T7 whole", and the messages in hooks/test_mutate_ci.py near :2076 and :2925.
3. Python versions: positions inside an f-string are wrong before 3.12. CI runs 3.9 too. Test an f-string site on the oldest version that is installed here, and skip nothing.
4. Offsets from `ast` are UTF-8 bytes, not characters. A case with non-ASCII text before the site on the same line.

A prototype of the word-level edit, with parentheses round nested and/or operands, ran on 7,901 banchi sites with 0 mismatches (Python 3.13): scratchpad a5fda2c6159414165/myedit.py. Read it before you write your own.

hooks/mutate_shared.py and hooks/mutate_guard.py are test content: a test-author edits them, a builder does not. A record-writer or the test-author writes the records.

**Not in this lane.** Bringing back the three suites that hooks/mutate_guard.py near :4387 leaves out: a follow-up. banchi's files.

**Done when:** the red cases of B1 are red first on origin/main, each for its own reason; hooks/test_mutate_js.py, test_mutate_replay.py, test_mutate_report.py and test_mutate_ci.py pass (whole in CI, by class here); on a copy of banchi with one added line in server/send_routes.py and one in server/pipeline_routes.py, `--changed --limit 2` calls neither suite "not green on the clean source"; and the report gives the wall time of that run before and after, because send_markdown.py now runs whole on each surviving fault.
