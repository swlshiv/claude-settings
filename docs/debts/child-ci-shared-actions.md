# Child repos keep their own copies of draft and queue CI logic

**What.** Draft and queue logic lives in each child repo's `.github/scripts/ci-scope.sh`. The deferred plan is one lane, `child-ci-shared-actions`. `actions/queue-scope` holds the merge queue rule read; no child repo calls it yet. The plan moves that logic into one shared action. It also adds `slugs` and `hookpaths` checks to `actions/claude-md-cites`, in report-only mode. No roadmap step holds this lane. A search of the roadmap branch found none.

**Where.** `.github/scripts/ci-scope.sh` in each child repo, and `actions/claude-md-cites` in this repo.

**Decision.** `shared-savings-mandate` (one shared home for each job across the owner's repos).

**Retire.** Closed when the child repos call the shared action and no copy of the draft and queue logic remains. No test file yet.
