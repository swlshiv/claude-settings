# Lane `lane/draft-split-next-two`: the two files that now hold a draft run longest run in parts

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: today's origin/main, which holds pull request 6041 (a file whose row in .github/scripts/suite-seconds.json has `shard` runs in parts on Linux and Windows).

**Why.** The owner's aim is less CI waiting time with no test dropped that can catch a break. Measured 2026-12-28 over the 61 newest successful runs of lane-touched-tests (scripts qs/draft_slowest.py and qs/draft_files.py, results logs/draft_slowest.json and logs/draft_files.json, all in the scratchpad): median 15.9 min, 80th percentile 22.8 min. The file that ran longest in the slowest job:
- lint/test_report_guard.py on macOS, 14 of 61 runs: 534 to 687 s. Its row says 244 s (a Linux time). It splits itself with REPORT_GUARD_SHARD (its last lines). A change of words in agents/*.md picks it too, so a draft of words alone waits about 12 min for it.
- hooks/test_checks_never_raise.py on Linux, 10 of 61 runs: 622 to 1013 s. Its row says 322 s, so the balance is wrong as well. It splits itself with NEVER_RAISE_SHARD (its header, near line 23): the proofs around the fuzz run whole in every part, so a part costs more than its share.
- lint/test_compliance_probes.py, 10 of 61, runs in parts since 6041. Not this lane.

**The work.**
1. The macOS leg reads `shard` as the other two legs do: macos_entries (.github/scripts/touched-tests.py) cuts such a file with the same switch_split, and the run step of .github/workflows/lane-touched-tests.yml for macOS sets the variable of each part, as the Linux and Windows steps do. One mechanism, no second one.
2. The rows of the two files get `shard` and true seconds, read by REST from job logs, with the sample count and the source, as the file's `how` asks. A table row holds one `s` for Linux and macOS together: say in the report how much the two differ for these files, and use the slower leg's time unless the code reads a time per leg already.
3. For test_checks_never_raise.py measure the part that runs whole in every shard. When it is over a third of a part's time, say so, and pick the shard count that is still fastest; change the split rule only if the plan would else be slower than today.
4. The texts that say which legs split (the header of touched-tests.py, the `how`, a decision or note) say what is true now.

A Red-run line or a class name that asks for named cases stays as it is. MACOS_SHARDS and LINUX_SHARDS stay as they are.

**Not in this lane.** More runners, a time cap, a change of what a queue run or a ready run does, another file.

**Done when:** red first: a draft that edits only lint/test_report_guard.py plans it over both macOS runners, and one that edits only hooks/test_checks_never_raise.py over the Linux runners; the parts together hold each case once (the file's own listing or count, not a stand-in); a file with no `shard` stays whole on macOS (control); a pick of both files and small ones keeps each file once. The report gives the planned longest runner before and after, in seconds, per file.

**Added 00:57 CST Dec 28, from the draft run 52239393611 of pull request 6049 (it holds 6041).** The five parts of lint/test_compliance_probes.py took 259 to 397 s each, so that split works. The run still takes over 28 min, for two reasons that this lane mends:
- macOS, shard 2 of 2: 28 min, while shard 1 took 7. Real macOS seconds beside the table's `s`: lint/test_report_guard.py 629 (244), hooks/test_session_start.py 466 (144), hooks/test_ci_wake.py 357 (72), janitor/test_session_end_sweep.py 153, lint/test_report_guard_remedy.py 55. The table's one `s` cannot balance macOS. So give a row a macOS time of its own where it differs much (`macos_s`, read as `linux_s` is read in `windows_units`), for each file that the macOS list can hold and whose macOS time is over 60 s: medians over at least five runs, with the source. This replaces "use the slower leg's time" in point 2. The red case for it: a pick that is balanced wrong by the Linux times and right by the macOS ones.
- Linux, shard 3 of 3: hooks/test_checks_never_raise.py whole, beside one compliance part.
The report also gives the planned longest macOS runner for this pull request's pick, before and after. When it stays over 15 min with two runners, say what three would give; do not raise MACOS_SHARDS here.
