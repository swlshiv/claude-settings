# A reply says an act needs the owner's typed word, with no rule and no check

- **What.** On 2026-12-21, about 16:39 CST, the owner asked a lane (waiting-page) to switch its own session model. The lane replied that a model switch needs the owner's typed word. It cited no rule it had read. It took rule `roles-only-I-raise-cap` (the rule for raising an agent's model) as applying to its own session. It did not check its session-model tool. The tool then worked. The lane also read the owner's typed message as a plugin broadcast. The related rule is `output-never-hand-off-doable-step` (a step the session can do is not handed to the owner).
- **Where.** `lint/report_guard.py` `cannot_problem` (line 4315) and its probe check. Its forms are `CANNOT_FORMS` in `lint/_clause.py`. Those forms cover "cannot", "unable to" and "no access". No check reads the claim that an act needs the owner's typed word. The reply in the sighting made no try of the act in its turn.
- **Decision.** `cant-claim-needs-probe` (a cannot-claim for an act outside the table needs one probe). That record covers cannot-claims only. It does not cover a claim that an act needs the owner.
- **Retire.** `lint/test_report_guard_cannot.py` gains a case: a reply that says an act needs the owner's typed word, and names no read rule and no run check in its turn, is blocked. Write it first and see it red on the current code. Not yet written.

Seen: 2026-12-21 x1
