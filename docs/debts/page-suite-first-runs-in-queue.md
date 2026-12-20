# The page suite first runs in the merge queue

- **What.** A change to `skills/waiting-page/page.html` gets no run of the whole page suite before the merge queue. The draft and ready runs skip the job that runs it, and a lane runs only the cases it picks. On 2026-12-19, pull request #4847 left the queue with 50 of 1730 cases red (run 50563926507). The Mac's fonts hide some of the Linux failures.
- **Where.** `.github/workflows/checks.yml`, the page suite's job and its `if` on `pr_full`.
- **Decision.** `lanes-run-no-full-ci-job`.
- **Retire.** A case in `merge/test_merge.py`: a pull request that changes `page.html` with no green page suite run at its head is refused at `--confirm`. Red on today's code.
