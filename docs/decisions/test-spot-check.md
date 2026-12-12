# Once a week, an agent reads every new test for repeats

## The ruling

Owner, 14:18 and 14:53 CST Dec 12, 2026. The mechanical checks miss repeated tests. Once a week a Sonnet agent reads every test added or edited since the last run, and must catch a repeat that came from a separate pull request ("there's no reason to be so limited in its scope?"). No sample: every test is read.

## What it reads

`lint/spot_check_pack.py --since <commit> --out <dir>` ranks each test added or edited since the commit against every test in the tree at HEAD, old and new. The rank is TF-IDF cosine over the words and adjacent word pairs of each test's name and body. A word in 10% of the cases or more counts toward no match. It is rank only: each target is packed with its 5 nearest whatever their score, because a 60% likeness cutoff drops half of the known repeats.

- Python tests go by the `ast` parser: `test*` functions, module-level `case_*` functions, and each top-level row of a guard case file in `tests/guard/`. A test path is `is_test_rel` in `hooks/guard_paths.py`.
- A test file with no case splitter (JavaScript, shell, a Python file the parser cannot split) goes in as raw added lines, with no old twins. The run prints each such file. A repeat there is found only inside the week's own text.
- Packs are ordered by test class. A pack holds about 25,000 tokens. Reason: one Sonnet agent reads one pack, and the median past Sonnet run in this repo ended near 145k tokens of context (the plan's own measure of 751 runs), so a pack is about a sixth of that and leaves room to think and answer. That an agent finds planted repeats at this size is unmeasured; the plants measure it.
- The run prints tests added, edited and packed, packs, estimated tokens (characters / 4, an assumption), each file it could not split, and each class split across packs. It exits 2 with `unknown: <why>`, and writes nothing, when a commit cannot be read or the plants file cannot supply a pack.

## How the agent is checked

`lint/spot_check_labelled.json` holds known pairs: repeats and look-alikes, each with its source (a past fold, or hand-written and marked). A plant must have one sure answer, so each look-alike is two cases that assert opposite sides of one rule (allowed against refused) and names the code change that tells them apart; the two past folds 884f95a198 and d40b09d0c3 are no plants, because their own commits call them repeats and a reviewer named a change that tells them apart. The file states how many of each go in a pack. Each pack carries those under neutral ids; the answers sit in `key.json` beside the packs and in no pack. Give an agent its one pack file only.

The agent replies with `{"repeats": [[id, id], ...]}`. `--score` reads the answers against the key. A pack that missed a planted repeat is read once more by a second agent (`--retry`); it never loops, and a pack still missing a plant is not trusted. A look-alike named as a repeat is counted in the score and does not distrust the pack. The stamp, `roadmap/data/meta/test-spot-check.json` on the record branch, holds the commit judged, the time, the pack count and each pack's score and trust. A run with a pack not trusted keeps the old commit, so no test is skipped.

## Who runs it

Triage, from the upkeep row "test spot check" in the roadmap build (`skills/roadmap/build.py`, `spot_check_summary`). The row shows only in a checkout that holds the plants file. It reads `due` when the stamp is over 7 days old with every pack trusted, and prints the pack command for the commit judged. A missing or malformed stamp, a pack missing from it, or a pack not trusted reads `unknown`. Triage packs, starts one Sonnet agent per pack, scores, reads the second time where asked, opens both tests of each claimed repeat, files one roadmap step with the confirmed list, and commits the stamp to the record branch.

## Cost

Measured Dec 12, 2026 over 0ec9ecb7dd..7fb12714f9 (the last 7 days of main): 1,377 tests added, 404 edited, 35 packs, about 809,000 tokens of pack text (estimate), and 21 raw files. The refuter measured about 600,000 tokens for the tests alone; the nearest 5 and the plants add the rest. Each pack is one agent read; a missed plant adds one more read of that pack. The agents' own total spend is unmeasured; the first run's usage replaces this line. The owner, 15:28 CST Dec 12, 2026: "no i just meant that's fine idc what the number was". He accepts the weekly cost whatever it comes to; there is no cost cap, and the figure above is a measure only, dated Dec 12, 2026. The script is git reads and file reads, once per run (about 40 s). It adds no timer, log or long-lived process.

## What it gives up

- A repeat worded very differently from its twin, so that few words are shared, may fall outside the nearest 5. On 30 known folds the twin lands in the top 5 for 28 (either twin new), and for 24 in both directions; in the top 10, 28 and 27. The two misses sit at rank 15 and rank 119 or lower.
- A test that shares no telling word with any other has fewer than 5 neighbours, or none, and goes in alone: padding it with unrelated tests only costs tokens. The run prints how many went in with fewer than 5 and how many alone.
- Raw files (shell, JavaScript) are read only against themselves.
- A test moved to another file reads as added.
- Three planted pairs per pack (two repeats, one look-alike) show the agent is awake, not its true hit rate. An agent that reads the pack text only cannot see the plants' history; it could still spot one by finding it absent from main, which this record does not stop.

Kind: process
Home: lint/spot_check_pack.py
