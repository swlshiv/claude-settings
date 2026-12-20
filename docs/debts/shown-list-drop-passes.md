# A write that shortens `shown` can drop an option

- **What.** `frozen_letters_hit` in `hooks/question_form.py` checks a page item's options only against the write's own `shown` list. A write that drops option c and also sends `shown` with a and b passes. The yes/no hint invites re-filing an item, so this is likely to be hit.
- **Where.** `hooks/question_form.py` `frozen_letters_hit`.
- **Decision.** option-keys-are-letters (a shown option is never dropped).
- **Retire.** A write that drops a shown option and shortens `shown` is refused; the case goes red on the old code, then green.
