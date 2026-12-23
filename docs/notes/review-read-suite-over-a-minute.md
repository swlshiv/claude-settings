# review-read-suite-over-a-minute

Seen 2026-12-22 22:22 CST: after the review test move (PR 5432), `python3 merge/test_merge_review_read.py` took 93 to 99 s on the owner's Mac, over the one-minute whole-file limit. `.github/scripts/suite-seconds.json` holds no `files` row for it, so the load brake still allows a whole local run.
