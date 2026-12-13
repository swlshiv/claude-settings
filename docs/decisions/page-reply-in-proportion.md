# A reply to the owner on the page is in proportion to his comment

## The ruling

Owner, 21:31 CST Dec 11, 2026, waiting-page chat, "approved" on option a: a model judge reads each write of a page item's `reply` beside the owner's latest comment on that item, and refuses a reply that is not in proportion to it. The judge reads the rule text from its one home, rule `style-simple-answer-short` and its neighbours in `output-styles/shiv-stylisms.md`, at judge time. The rule text is never copied into code (rule `building-allow-list-is-the-constant`). No fixed number limits a reply (owner, 14:00 CST Dec 11, `static-numbers-banned`).

- In proportion: the reply answers first, uses no list unless the comment asked for steps, and carries only the evidence or background the comment asked for. A reply is long only when the comment asked for full detail.
- The owner's ask, 21:26 CST Dec 11: the brevity rule is one shared space, implemented everywhere a front end writes to him, not one rule per surface. The judge's rule-reading function is the one home, for the page `reply`, question lines and chat. Today the page `reply` alone calls it. Decision `question-form` holds the question lines.
- Owner, 21:50 CST Dec 11, "approved, shiv-stylisms drops the 1-3 sentences": `output-styles/shiv-stylisms.md` line 22 ("Answer a simple question in 1 to 3 sentences.") becomes "Answer in proportion to what was asked: the answer first, no list unless steps were asked for, no evidence or background nobody asked for." The judge and chat replies then follow one rule with no number; chat replies lose the 3-sentence anchor.
- Cost the owner accepted: one model call per `reply` write (pinned in `hooks/test_call_judge.py`), and a judge that can be inconsistent.

Kind: build
Plan: docs/decisions/page-reply-in-proportion.md#the-ruling (all)
Home: hooks/call_judge.py, hooks/question_form.py (lane `reply-judge`, own pull request, reviewed as a guard)

## Why

Measured at 20:55 CST Dec 11 on the live page: 94 of 110 items carried a `reply`, median 100 words, longest 478 words, answering a four-word comment. No rule read a page `reply`: it is a data write. A blind pass at 21:27 CST over 18 comment and reply pairs gave the same verdict twice from the judge on all 18 (8 refused, 10 passed, a long reply to a comment that asked for full detail passed). A sentence count refused 16 of 18, including that reply.

## Where it is built

- A reply with no comment in the write (an item `reply` with no `lastAnswer`, or a `str_replace` on an item's `reply`) is judged, and is never refused for its length or detail: what he asked is unseen.
- A `set` writes a whole document, a new item or a restore of the repo copy (merge or rebuild), and its `reply` is not judged. A session replies with `update` or `str_replace`.
- An ask's `reply` is judged beside the ask's `text`. No session writes `text`, and a hook cannot read the page's database, so the judge reads the words from the writer's last read of that ask in its transcript. A reply to an ask the session never read is refused, and the refusal says to read it.
- Cost of that read (`ask_words`, pinned in `hooks/test_call_judge.py`): one backwards read of the transcript for each ask reply, as far as the last read of the ask, and the whole file when the session never read it.

The page clamp ("Show more") and the `SKILL.md` reply form ride in the one landing of page code.
