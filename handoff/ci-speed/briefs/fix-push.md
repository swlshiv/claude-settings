# Fix the round 1 findings of lane/push-guard-reads-file

Read common.md first. Round 1 was a FAIL at e39cfc80acc7c7ba1c2c2679b033994e70f95db2. Keep 27f1431238 (tests) and e39cfc80ac (build). What the lane does: the red-run push guard reads the file of `git commit -F <file>` when the push is in the same call.

For the test-author:
- **F1, blocks.** tests/guard/s43410-red-run-commit.py, lines 174 to 178: the known-limit loop still allows a lone `git commit -F msg.txt` with a test file staged. Take that form out of the loop, pin the refusal for a lone `-F` of an existing file if s43400 does not already, and correct the header comment at lines 4 and 5 ("its own -m message").
- **The real incident.** Pin that this call is read and refused when the file holds no Red-run line: `git branch --show-current; git add <test file> && git commit -F <file> && git push origin HEAD:<branch>; git rev-parse HEAD`. That is the call that made pull request 5806 need a replacement.
- **Comment lines.** Pin that a line starting with `#` in an -F file is kept, as git keeps it.
- **F5.** Pin that `git commit -F none.txt --trailer "Red-run: none: x"` with the matching Case line is allowed, and the `-m` form too. Debt red-run-trailer-flag-skipped names the `-m` half.

For the builder:
- **F2, blocks.** docs/decisions/red-run-trailer-on-test-commits.md, item 9 (line 16) and the Cost paragraph (line 74) still say that a message from `-F` gives no hit, and that only the `-m` text and heredoc bodies are read. Rewrite them to match lines 55 to 57.
- **F3.** hooks/guard_merge.py, near lines 1429 and 1446: the refusal of an `-F` commit speaks of `-m`. Say "its message", and "with the trailer in the message (the -m text or the -F file)". Check the pins on that text in s43400 and s43410.
- **F4.** hooks/guard.py, lines 357 to 362: the rule header must name the `-F <file>` read.
- **F5.** Add each `--trailer` value to the message's last paragraph, for `-m` and `-F` alike. Delete the debt red-run-trailer-flag-skipped when its Retire part is met.
- **F6.** docs/debts/push-chain-misses-file-message.md: the file-message gap closes with this lane. Move the Verified-line part to its own debt, with a slug that names it and `Seen: 2026-12-24 x1`, and delete the old file.
- **F7.** `guard_cite._read_message` (hooks/guard_cite.py:354) already reads a commit's -F file. Keep one reader, with the stricter guards, and use it in both.

Proof: GUARD_FAMILY=red-run and the cite family pass whole; the guard's dispatcher and rule checks pass.
