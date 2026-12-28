# A merge queue on every repo clashes with private repos that have no CI

**What.** A merge queue on main needs the `all-jobs-passed` check to report. A private repo with no hosted CI has no check to report, so its queue waits. The owner's ruling of 2026-12-21 21:18 CST says hosted CI in a private repo comes only once the repo is brought to compliance. PR #5397 records that ruling. What "brought to compliance" means is in decision `private-repos-no-ci` (owner, 2026-12-22 23:34 CST). Step `c-ci-reactivate-private-repo-ci` (roadmap branch) says the decision may be stale, because degen got hosted CI back on 2026-11-28. The owner's words on queues, 2026-12-22, relayed by the Mac session: "all repos are to get merge queues yes". The owner has not been asked how "the same in every repo" should apply to private repos. The decision stays as written until the owner rules.

**Where.** Each private child repo, and the merge queue rule on each repo's main.

**Decision.** `private-repos-no-ci` (a private repo gets no hosted CI until it is brought to compliance).

**Retire.** Closed when the owner rules on whether private repos join the queue, and the ruling is recorded in the decision. No test file yet.
