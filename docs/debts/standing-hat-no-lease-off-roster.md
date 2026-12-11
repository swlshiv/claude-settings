# A standing hat with no lease is off the roster

- **What.** The consultant and the batch runner session numbered 10 are cloud hat roles with no lease today: `ls-remote` lists only `lease/coordinator` and `lease/triage`. The roster is derived from the hat leases, so they leave it until they take their lease. `target-id-in-roster` then refuses a send to them unless the sender saw the id.
- **Where.** `hooks/own_session.py`, `lease_roster_rows`. `hooks/guard_merge.py`, `target_roster_hit`. `hooks/sendmessage_state.py`, `standing_role_target`.
- **Decision.** `brief-ids-in-roster` (a brief names a slug or a role, and the session looks the id up in the roster).
- **Retire.** Both holders take their leases (`lease take consultant` and `lease take batch-runner`), and the roster names them. `hooks/test_session_start.py` must hold a roster case for a taken hat, and it must pass.
