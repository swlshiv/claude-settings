# A fix check after a clean merge of main is spawned, and it can use up the review rounds

**What.** A session ran a fix check after a clean merge of main. Decision `pr-review-record` says a clean merge of main takes no fix check ("A clean merge of main takes none."). The check failed on a sentence that the merge did not bring in. That failure used up the review rounds of pull request 5512. The way out was a new pull request, 5537.

**Where.** `hooks/guard_agent_spawn.py`, the spawn guard, which reads the fix check marker (`FIX_CHECK_MARKER` in `hooks/shared_names.py`). No check stops the spawn.

**Decision.** `pr-review-record` (the fix verifier rules; a clean merge keeps the record).

**Retire.** The spawn guard refuses a `Fix check` brief whose live head differs from the reviewed head only by clean merges of main. A case in the spawn guard's tests shows the refusal.

Seen: 2026-12-23 x1
