# Strict asks no repo with CI on for a merge queue

- **What.** The rule: a repo whose CI is on merges through a merge queue. Owner, 2026-12-22, relayed by the Mac session: "all repos are to get merge queues yes". A breach that passes today: a child with a `pull_request` trigger, no `merge_group` trigger use and no queue rule on main. Strict reads tracked files only, and the queue is a GitHub setting.
- **Where.** `lint/compliance_probes.py`, groups `ci` and `facts`; decision `main-branch-protection`.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** A hand row, or a `facts` item, reads the rules of the default branch over REST and asks for a `merge_queue` rule where CI is on. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: M1
