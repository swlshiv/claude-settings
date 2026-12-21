# Plan: a derived test map, so a change to product code picks the tests that reach it

Roadmap step `test-map-design`. Design only: nothing here is built, and nothing changes what a test run picks until the owner rules on it.

Refuter: refuter opus, 2026-12-21, revise (run a4fa250ba79b97e2f)

Owner, 2026-12-20 12:40 CST, typed: "i think more valuable would just be that like derived mapping table that lets tests be determined / identified specific to the changes of the PR so less jobs overall need to run".

## What exists

- Suites are picked per changed file from what each tracked test imports or loads: `hooks/mutate_guard.py` `suites_for_paths`. No map is stored. The queue pick also follows imports to any depth.
- The pick is unioned with `WHOLE_TREE_SUITES`, so those run on every change that picks.
- The merge queue runs the pick (`.github/scripts/ci-scope.sh`, `suites=`). A change to a non-`.py` path or to the picker runs every suite.
- A draft on Linux and Windows runs edited tests, plus `REACHED_SUITES` on Linux (`.github/scripts/touched-tests.py`; owner ruling of about 15:20 CST Dec 13, 2026).
- Classes of `merge/test_merge.py` come only from that file's own changed lines (debt `merge-only-no-class-units`).
- Debt `whole-tree-census-coarse` already covers narrowing the whole-tree list and the run-everything fallback.

## Numbers (listed seconds, not timed runs)

Listed seconds are the per-file times in `.github/scripts/suite-seconds.json`. It lists only files over about a minute, so most suites have no time and every share below is rough.

- A typical picking merge lists 5107 s, of which the timed whole-tree suites are 3624 s.
- Dropping the import chain from the queue pick takes the other suites, over 17 recent merges, from 23,917 to 6,854 listed seconds: about 20 percent of the whole pick. The draft picker already omits the chain.
- At least 20 of 47 recent non-docs merges run every suite, and no option below narrows those.
- A name-based class map for `merge.py` would pick all 218 classes on 12 of 26 recent merges that touched it (matched against today's test file, so rough).
- Missed failures, and the cost of recording coverage: unmeasured.

## Options

| Option | What it does | Gain | Lose and drift risk | Guard |
|---|---|---|---|---|
| A. Narrow the whole-tree list | Split whole-tree suites into the cases that read the whole tree and the rest, which pick by import. | Reaches the largest share of a typical pick. | One audit per suite; the list drifts as suites change. | `WholeTreeCensus` keeps the list exact. |
| B. No import chain in the queue pick | The queue picks as the draft picker does. No map, no stored file. | About 20 percent of the listed pick. | A suite reached only through another module is missed; also narrows `bin/ci-job`. | A test seeds a change reached through one module and shows what is dropped. |
| C. Static class map for `merge.py` | Parse `merge.py` and the test classes with `ast`; map a changed symbol to the classes that name it. | A product-only change shows red on the draft. Closes `merge-only-no-class-units`. | Cuts no jobs: draft runs more. Blind to names built at run time. | An unmatched symbol picks every class; a seeded break shows red then green. |
| D. Coverage-recorded map | A daily run records the lines each test runs; the map is read from that. | Sees run-time calls. | A stored map goes stale between daily runs; new code has no record; recording cost unmeasured. | A file with no record picks as today. |

## What the daily full run does not cover

The daily run runs every suite, so it shows a map miss later. It does not stop one: `stable` moves on each green push run (`.github/workflows/stable.yml`), and push runs use the same pick. A miss can reach every session first.

## Recommendation

Measure before asking: time the untimed suites, then replay recent red queue runs against options A and B. B is the cheap baseline any finer map must beat. Do not build D. C is a separate question about draft coverage, not about running fewer jobs.

## Questions for the owner, after that measure

1. May the queue pick be narrowed (A or B)? Gain: fewer runner-seconds per queue run. Lose: a miss can reach `stable` and every session before the daily run shows it.
2. May a draft add the classes a product change reaches (C, changes the Dec 13 ruling)? Gain: an earlier red. Lose: draft runs run more tests.
