When a merge queue run goes red, its pull request held the front of the queue until the whole run ended. Now the first failed job ends that wait, and the run itself goes on, so it still names any second bad job.

This was a trial on the eight guard mutation jobs. Test pull request 5915 proved it: the failing job posted the required check as failed at 15:51:19 CST on Dec 26, 2026, and GitHub removed the entry eleven seconds later, while another job still ran.

- **All 74 jobs that the required check needs and that end in the wake step now do it**, where eight did.
- **It can only say red.** The posted result is a fixed word, so this route can never turn a red pull request green.
- **Only the front entry posts.** An entry behind others can still be re-run to green.
- **It works on Windows runners too.** The poster is now a small Python file, called through `python3`, then `python`.

**Gain, measured:** red queue runs from Dec 22 to 13:40 CST Dec 26, 2026. A post at each red that ends at the front saves 261 minutes over 21 runs. **Cost:** one read and one post for each failing job; nothing in a green run.

**What changes in permissions:** those jobs now hold `checks: write`, in pull request runs too, because GitHub takes no expression there. Decision `run-cancel` says so.

**Not built here:** a post at the moment a red entry becomes the front. In the same runs it would add 136 minutes over 24 runs, and it comes in its own pull request.

**Tests:** five cases are red before and green after. The new poster suite also runs in a Windows job. That route has not run on a real Windows runner before this pull request's CI.

Rules checked: ci-wait-reads-run-status — no change
Rules checked: run-cancel — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
