A test commit may say "GitHub proves that this case was red" (`Red-run: ci-pending:`). The step that proves it ran the whole test file three times per line, one run after another. On PR 5959, with two such lines, it took about 32 minutes, and it looked as if it hung.

- **Side by side.** The runs of all lines now go at the same time, one per CPU at most.
- **One run where two were equal.** Lines with the same command share the run at the head.
- **You can see it work.** The step prints `run start:` and `run end:` for each run, with the line, the commit and the seconds.
- **A stop is a stop.** When GitHub cancels the job, the script ends its test runs and says UNKNOWN.

**What does not change:** each verdict, each refusal and their texts. No line that was refused before passes now, except for the risk below.

**Known risk, in the record:** the copies share one machine. Two copies of a test that uses a fixed port or a fixed folder can clash, and a clash can fail a case. No such suite is known.

**Not built, with the reason:** running only the cases that the commit adds. A case that was red before would then go unseen.

**Not measured yet:** the time before and after. This machine was too busy for a fair measure. The first pull request with such a line gives it.

**Cost:** fewer test runs than before, no new file. More runs at once in one job.

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
