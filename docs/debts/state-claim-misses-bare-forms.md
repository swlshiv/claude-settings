# The reply judge misses bare state claims

**What.** `STATE_CLAIM` matches a fixed set of phrases: "no stored" followed by a word, "cannot say anything true", "says nothing true", and the absence wording listed in decision `reply-judge-samples-never-refuses`. It misses bare forms that state tool or store state as fact, such as "GCM has no saved login here.", "No login is stored here.", "Nothing is stored for github.com.", "The store is empty.", "node is missing.", "git is not available." and "jq is not found on PATH.". Such a reply reaches the older prompt, which checks state claims, only on a sampled Stop (Stops 1, 6, 11, and so on). On every other Stop the judge sends the newer-rules prompt alone.

**Where.** `hooks/reply_judge.py`: `STATE_CLAIM` and `has_state_claim`, the trigger that selects the older prompt. The older prompt's state-claim and absence sentences sit under rule `verification-report-unknown-reads`. The regex also matches honest text, which the note `state-claim-regex-nits` records.

**Decision.** `reply-judge-samples-never-refuses`, the reply judge that never refuses. It lists the state-claim trigger and its cost.

**Retire.** Not yet built. A unit case beside the judge's tests that sends each bare form above to `has_state_claim` and expects a hit. Write that case first and see it red on the current code.

Seen: 2026-12-13 x1
