# A review brief asks for owner quotes the reviewer cannot see

- **What.** Claude's round-1 review brief asked the reviewer to check exact owner quotes. The brief did not carry the words, so the reviewer could not see them. Related, not the same: note brief-quotes-ruling-text (a paraphrased ruling id in a brief).
- **Where.** `hooks/guard_agent_spawn.py` (the reviewer spawn guard). It reads the reviewer's model and round, and no check reads a quote in a brief. The guard that would stop it: a proposed check there that refuses a review brief which asks for exact owner words but holds neither the words nor a file that does. Not built.
- **Decision.** none
- **Retire.** `hooks/test_guard.py` gains a case: a round-1 review brief that asks for exact owner words, with no words and no file, is refused. Write it first and see it red on the current code. Not yet written.

Seen: 2026-12-18 x1
