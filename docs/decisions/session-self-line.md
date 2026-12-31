# Every session start says how a session addresses itself

## The ruling

`hooks/session_start.sh` prints one line that starts `your own session:` in every session, local and cloud, in a git tree or not. Layer: owner, 2026-12-22 23:35 CST, typed in a lane's chat: "approved", to the lane's quoted proposal "I would add a separate, unconditional "self" line that prints for every session, local and cloud. Then a later change to the tier line can't remove the hint again."

- The mistake (owner, 2026-12-17): sessions wrongly assume they cannot read their own record, though the desktop `get_session` takes the literal `"self"`. How often is unmeasured.
- The line is separate from the tier line. The tier line prints only for cloud sessions and sessions with a remote session id.
- An agent's compact start prints nothing, as before.
- No raw id is printed: whether the hook's `session_id` matches the desktop `local_` id is unmeasured.
- Cost, per session start: one `printf` builtin, no process, no file (unmeasured).

Protected by `SessionStartSelfLineTests` in `hooks/test_session_start.py`, red before the line landed.

Kind: process
Home: hooks/session_start.sh
