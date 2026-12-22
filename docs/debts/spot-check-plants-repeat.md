# A rerun of the spot check packs the same plants

**What.** `plants_for` picks the planted pairs of a pack by its pack number only. A pack run from the same commit, which the row asks for after a pack was not trusted, packs the same tests with the same plants. A reader that missed a plant once is judged again on that plant, and a reader of the new run can learn nothing new about its hit rate. Claude is likely to hit this: the row prints that command each time a pack is untrusted.

**Where.** `lint/spot_check_pack.py`: `plants_for` and `split_packs`. The row that asks for the rerun is `spot_check_summary` in `skills/roadmap/build.py`.

**Decision.** `test-spot-check` (its "Who runs it" section: a pack that was not trusted is packed again from the commit the run started from).

**Retire.** Closed when two pack runs from the same commit choose different plants for the same pack number, and a case in `lint/test_spot_check_pack.py` shows it. Until then, the decision says the plants come again.
