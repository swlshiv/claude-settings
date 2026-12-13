# The fix verifier accepts a fix head that merges an old lane commit

**What.** `merge <pr> --review-record --fix-check` accepts a fix head whose second parent is a lane commit the base already holds. Such a commit is no merge of main. Two other merges of lane commits are ruled in: the current head of another open pull request (21:30 CST Nov 19) and a commit that descends from the reviewed head (12:19 CST Dec 13 2026). Queued step `fix-verifier-takes-sibling-merge`, queued in chat on Nov 18-19. Not reproduced yet, so unmeasured.

**Where.** `merge/merge.py`, the `--fix-check` branch of `--review-record`. It accepts a merge when the head has two parents and `holds_head_gh` reads that the base holds the second parent. A second parent that is a lane commit already on the base passes that read.
**Decision.** `pr-review-record` (the review record, its `Fix check` line, and the fix verifier rules).

**Retire.** `merge/test_merge.py` holds a case, red first on the current code, where `--fix-check` refuses a fix head whose second parent is a lane commit the base already holds, neither descending from the reviewed head nor heading another open pull request, and passes a fix head that merges main.

## Ruling

Owner approved this at 00:16 CST Nov 19. Narrowed by the two rulings named in What; `pr-review-record` holds both.
