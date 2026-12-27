# Lane `lane/child-test-map-gaps`: a strict run judges a child's test map on every file, not only on recent changes

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: today's origin/main.

**Why.** Hole 37 of /tmp/claude-0/s/536499221305/scratchpad/qs/unchecked-list.md, debt docs/debts/child-test-map-gaps.md. The owner, 14:57 CST Dec 26, 2026: "ull already have my approval to tackle that full list + mechanically resolving it so things dont ever fall out of compliance". Decision strict-run: no file picks more than half of the tests, and each path has a test. Today the test-pick probe asks pick_check.py about the newest 20 changes only, so an old helper that picks 80% of the tests reads `in shape`.

**The work.** Under `strict` alone, the test-pick read judges every tracked path that is not Markdown, by the rules that a changed path meets today (`shared`, `no-rule`, `missing-test`, `checked-by`, `gone`, NEEDS_NO_TEST, the exception row of the child). A plain `test-pick <root>` run and `--count` stay as they are.

**Settle in the plan, with a measure:**
1. The cost. `select` starts one process per path, 8 at once at most (MOST_SELECTS). Measure on the clones how long the whole tree takes (degen has about 686 product files). Say how it is cut: many paths of one command where the profile's `select` takes them one line per path (`select_many`), one ask per folder or picker rule, or an answer kept for the run. State the final minutes per clone. No time cap (decision hang-stop).
2. The report. A child may have hundreds of hits at first. One line per file is right in pick_check; the strict report joins them (compliance_probes already cuts long lists): the count, the first few, and the command that prints all.
3. The named exceptions of decision strict-run ("The exception list (lane 2)", degen's server/api.py and server/db.py) hold as they do today.
4. What a deleted, generated or binary file and a test file itself read as.

**Files.** skills/ci-hygiene/pick_check.py (this session's file) and its suite; the test-pick part of lint/compliance_probes.py and its own case class. Open work beside it: pull request 5256 (picker-data-hop) touches the picker; read its diff and do not clash. `hooks/mutate_shared.py`, the `select` rows and lanes 1, 3 and 4 of the shared picker belong to the compliance session: do not edit them.

**Records.** Rewrite the debt in place so that its Retire line names one test class of lint/test_compliance_probes.py; keep its Holes line; do not delete it. The sentence of decision strict-run that says only recent changes are read, and ci-hygiene step 22, where a sentence becomes false.

**Done when:** the breach is red first (a helper that picks 80% and stands outside the newest 20 changes); controls pass (a narrow old file, an old wide file on the exception row, an old config path with a check); the read runs on the six child clones, and the report lists per clone the time, the count of wide files and of files with no rule, and a judgement of ten hits each.
