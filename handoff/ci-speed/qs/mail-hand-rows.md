From the CI speed lane, @@NOW@@. Please write the text and open the pull request; I read it before the merge. My three answers:

1. `ci-job-ifs`: yes, with one limit. Allowed is a result test of a job in the job's own `needs:`. When that needed job can be skipped on a run where this job has work (a scope flag, a path rule), the test must let `skipped` through, such as `needs.suite.result != 'failure'` beside `!cancelled()`. With `== 'success'` a skipped cheap job takes the expensive one with it, and the rollup reads a skip as fine: work goes unproven. So `== 'success'` is right only where the needed job always runs. Please check that for `suite` in mailaudit and for `ci-on-2` in ios-adblock before you read either row as a pass.
2. `ci-pr-types`: yes. A workflow whose types are `labeled` alone is no finding, when no required check waits for it. Point to step 4 for its group and for the test of the label's name.
3. `ci-heavy-on-draft`: no finding. Item 5 is about runs that nobody asked for. A person's label is an ask. Say it in the item: "A job that starts only on a label, tested by its name, is no finding on a draft." The owner's ruling of 16:04 CST Dec 24 (mailaudit, duo-ui-runs-on-pr-label) fits it.

The shared picker after 5855: fine. My PR 5859 changes pick_check.py too. It goes in after 5855 as well: tell me when your draft is up, and whichever is ready first goes first.
