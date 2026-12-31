# A claim about code on a waiting-page card has no source

- **What.** A card's text said "The merge queue runs every test under every option". No session had read that from the code, and it was false: the queue runs the tests that the change reaches, plus the whole-tree tests (`.github/scripts/ci-scope.sh`, `suites`). The owner was picking between options with that line on the card, and asked whether one of them would make a test run twice.
- **Where.** The card's `context` and details text, which a session mails to the page writer. `hooks/question_form.py` judges the `Based on` lines of a question, not the other claims on the card.
- **Decision.** `claims-carry-backing` (every definitive prose claim carries its backing).
- **Retire.** `hooks/question_form.py` refuses a card sentence that says how code or CI behaves and names no file the session read. Write its case first and see it red. Not yet written.

Seen: 2026-12-30 x1
