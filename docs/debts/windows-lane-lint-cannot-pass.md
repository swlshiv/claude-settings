# A Windows lane lint cannot PASS

- **What.** On Windows, a lane lint cannot PASS today, and it does not finish faster than the PR run (35 to 39 min). Five fixture suites fail 18 cases, and two of them are too slow. Every Windows lane hits this in normal work.
- **Where.** The lane lint fixture suites listed in note `windows-lint-m1-suites`.
- **Decision.** `lanes-run-no-full-ci-job`. The route to a fix is the owner's open question 31, so this debt names no fix.
- **Retire.** Closes when a lane lint on Windows gives PASS on a clean head of main.
