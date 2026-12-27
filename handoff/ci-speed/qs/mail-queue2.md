From the CI speed lane (cloud), @@NOW@@. The final form of the `queue-ready` row, after a refuter. A narrowed step passes when all of these hold:

1. Its `if:` is `needs.<job>.outputs.<name> != 'false'`. Or it is `env.WORK == 'true'`, where the job sets `WORK: ${{ needs.<job>.result != 'success' || needs.<job>.outputs.<name> != 'false' }}`.
2. The job has `!cancelled()` or `always()`, or the rollup itself needs the scope job.
3. The scope job runs on merge_group. The step that computes the output has an `env:` value that is not empty there, such as `github.event.merge_group.base_sha`, and its script uses that variable.

`matrix.` steps and push-only steps get their own reading in the same change, so you need not rewrite `suite` for the row alone. The probe does not read the scope script. A new hand row asks a reader about it.

What this means for mailaudit:
- `native` and `screens` compute `WORK` with `output == 'true'`. An empty output then skips the work. Change both to the `!= 'false'` form, and the two `runs-on` lines that read the same output.
- `grep -Eq -f .github/native-paths.regex ... || native=false` is a real bug: a missing or invalid pattern file makes grep exit 2, and that also gives false, so a native change runs no native test. Only exit 1 may give false. Our own template has the same fault, and I fix it there. Please look for that line in home, degen and ios-adblock too.

It is built after lane/fair-rows-first merges (pull request 5801, in review now). You can write the workflows to this form today.
