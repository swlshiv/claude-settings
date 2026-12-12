# A standing hat with no lease is off the roster

- **What.** In every project-ops repo, a standing session that has not taken its hat lease is off the roster, because the roster is derived from the hat leases. A `send_message` to its id is refused by `target-id-in-roster` unless the sender saw the id. A `SendMessage` to it loses the no-judge fast path, so the wording judge reads it. The fix: each repo's standing sessions take their lease with `lease take <hat>`. Here, the consultant and the batch runner (session numbered 10) of claude-settings have none today: `ls-remote` lists only `lease/coordinator` and `lease/triage`.
- **Where.** `hooks/own_session.py`, `lease_roster_rows`. `hooks/guard_merge.py`, `target_roster_hit`. `hooks/sendmessage_state.py`, `standing_role_target`.
- **Decision.** `brief-ids-in-roster` (a brief names a slug or a role, and the session looks the id up in the roster).
- **Retire.** Each project-ops repo's standing sessions have taken their hat leases, and the roster names each one. This repo cannot check the other repos. `hooks/test_session_start.py` must hold a roster case for a taken hat, and it must pass.
