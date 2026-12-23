# A cloud lane cannot mark its own pull request ready

**What.** A cloud lane may be unable to mark its own pull request ready. In cloud, `merge <pr> --ready --role lane --step <step>` passes the ready checks, then posts `pulls/<pr>/ccr/ready_for_review` and reads the pull request back. GitHub accepted that route once (route `pr-ready-gh-api-cloud`, its evidence). If it is refused or the pull request still reads as a draft, the lane hands the mark to a session on the owner's computer. The MCP ready mark is no fallback: the guard rule `merge-role-proof` refuses it to a lane, and a cloud session on 2026-12-23 had no GitHub MCP tool.

**Seen in cloud.** On 2026-12-23 at 14:18 CST, the guard rule `merge-role-proof` refused `merge 5560 --ready --role lane --step cloud-parity`, because the session stood on its assigned branch and not on `lane/cloud-parity`. The call never reached GitHub. At 15:11 CST the same call for PR 5565, from `lane/cloud-parity`, worked: the pull request read back as no draft, at the head that CI had checked. Left to do: the records and the code comments that call the answer unmeasured.

**Where.** `merge/merge_host.py`: `Host.cloud_ready`. `merge/merge.py`: `READY_ROUTES`. `hooks/guard_merge.py`: `lane_mcp_ready_hit`. Cases: `ReadyMarkHost` in `merge/test_merge.py`, which answer the route themselves.

**Decision.** `draft-until-reviewed` (every PR opens as a draft; ruling Q2: a lane marks its own PR ready after its review).

**Retire.** A live cloud run of `merge <pr> --ready` marks a lane's own pull request ready, and route row `pr-ready-gh-api-cloud` records the measured answer: both are done. Close it when no record or code comment calls the answer unmeasured.
