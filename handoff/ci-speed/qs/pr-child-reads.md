Four reads of the shared compliance checks gave a child repo a line that no honest edit could clear. Banchi met all four.

- **A mockup needs no test.** An `.html` file anywhere below a repo's design folder is excused now, not only below a folder named `mockups`. A script or a data file there still needs one.
- **A light job may run on a draft.** A job that the repo lists as a lint job (`merge.lintJobs`) is light for this row. So is a step that only installs packages. A listed job with a test or build step stays a gap, and so does a macOS job.
- **A person's reading can clear a job that cannot be listed.** The reading quotes every working line of the step. The unknown line prints the exact text to commit, so nothing has to be guessed.
- **A path that reaches every test says why.** `pick_check.py --also` prints the reason beside it.

One sentence in note `ci-push-only-read-gaps` was wrong and is corrected.

Run on the six child repos: only banchi changed. One unknown line is gone, and the others name an edit that works.

**Limits:** `npm ci` counts as light even when the package runs a build after the install. A script line that itself holds `" and "` cannot be cleared by a reading, only by the list.

**Tests:** each point is red before and green after, with controls for a hidden Mac runner, two jobs that share their first line, and a lint job list that the merge tool would refuse.

Rules checked: strict-run — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
