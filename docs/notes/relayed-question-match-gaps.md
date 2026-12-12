# Relayed question match: known gaps

Source: round 3 review of PR 4654, step relayed-question-reaches-page. Mistake class is a missed or extra send, never a wrong block of work.

- A curly apostrophe in the peer mail against a straight one in the quote (`Isn’t` vs `Isn't`), a `?!` ending, a quote of 3 words or fewer after a label, and a question hard-wrapped over lines are not matched, so no send is owed. Only whitespace, case and markup are normalised.
- A history quote of an answered peer question (`the lane asked "Should we merge it?" and the owner said yes`) owes one extra send.
- The test fixture `peer_msg` has no newline after its wrapper, so a body that ends in the question is not pinned in its real form.
- The module docstring (top of `lint/report_guard.py`) still says a "?" counts only outside quotes.
