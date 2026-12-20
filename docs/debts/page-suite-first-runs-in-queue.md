# The page suite first runs in the merge queue

- **What.** A change to `skills/waiting-page/page.html` gets no run of the whole page suite before the merge queue. The draft and ready runs skip the job `checks-waiting-page`, and a lane runs only the cases it picks. On 2026-12-19, pull request #4847 left the queue with 50 of 1730 cases red (run 50563926507). The Mac's fonts hide some of the Linux failures.
- **Where.** `.github/workflows/checks.yml`, job `checks-waiting-page`, and its `if` on `pr_full`.
- **Decision.** `lanes-run-no-full-ci-job`.
- **Retire.** A pull request that changes `page.html` gets a green `checks-waiting-page` run before it can be enqueued. Red on today's workflow: a pull request with one red page case reaches the queue.
