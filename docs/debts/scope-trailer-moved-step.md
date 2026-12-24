# A moved CI step breaks the proof of an older branch's declared narrowing

- **What.** A `Scope-narrow` trailer names the job and step that prove its narrowing. The scope differential compares a branch's base with the merged head, so it reads every such trailer since the base again, against today's `checks.yml`. When a later pull request moves the named step to another job, the proof fails (F3) on each open branch whose base is older than the trailer. Such a branch goes red for a change it did not make. The moving pull request stays green, since its own base already holds the trailer. The merge queue and main stay green too.
- Seen: 2026-12-23 x1. #5587 moved the `Guard wrappers fixture suite` step out of `checks-windows-rest-2`. The trailer of bc5f078f41f names it there. #5250, a plan document, went red at ef1a0d5e29c.
- **Way out today.** Merge main into the red branch. Its base then holds the trailer.
- **Where.** `lint/test_scope_differential.py`: `proof_problems` looks up the exact pair of job and step, and `real_range_trailers` reads the whole range.
- **Decision.** `none`
- **Retire.** Closed when `lint/test_scope_differential.py` holds a case where a trailer names a step that now stands in another job, gated on the same flag, and the narrowing still passes its proof.
