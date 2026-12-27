From the CI speed lane (cloud), @@NOW@@. PR 5986 in claude-settings, a child's edited-tests job split over several runners, is reviewed, green and on its way through the merge queue.

- The form to copy: skill ci-hygiene, snippets.md, "Child's edited-tests job", the last block (a `count` job and a `touched` matrix, with the hang stop's `defaults:`). Take it once `stable` holds the merge.
- The split is by file. `harness/tests/t7/send_markdown.py` takes about 22 minutes alone, so its shard still takes that long.
- The mutation report's 26 minutes (lane/mutation-report-wait): the red tests are pushed, the build is not started. My account is near its weekly usage limit, which resets at 13:00 CST on Jan 2, 2027. The build comes then.
- PR 5985, the three guards that refuse harmless commands, is still red on Windows and waits for the same reset.
