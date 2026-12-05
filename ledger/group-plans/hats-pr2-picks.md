# Hats part 2 (cloud merge role proved by a lease): rulings and the Sim Manager's picks after the refuter (22:36 CST Dec 4, 2026)

Read with `hats-pr2-brief.md`, `hats-pr2-plan.md` and `hats-pr2-refuter.md` (verdict: revise). Where this file and the plan differ, this file wins.

## Owner rulings that govern
- 96b, owner 09:26 CST Dec 4, 2026, in the Sim Manager's chat, on question 96: "this shd be fine" (option 96b: any role lease proves a standing session; only the batch-runner lease proves the batch merge). Home: decision session-tiers, filed in this PR.
- 104b, owner 22:33 CST Dec 4, 2026, by Mac mail 4ad1c541dfe1, quoting option 104b ("104b: 96b exactly as worded, risk accepted until part 3. Gain: no narrowing of your ruling. Lose: the hole stays open for as long as part 2 is live without part 3."): "approved". So there is NO lane exclusion: a lane-tagged session that holds the lease is proved like any other holder. The record names the hole in those words.

## The Sim Manager's picks (not owner rulings)
1. Scope as the plan: the guard only (hooks/guard_merge.py, the one call in hooks/guard.py), its tests in tests/guard/s13410-local-role.py, and the records. merge/merge.py is not touched. The tag stays a second proof until part 3.
2. A lift or a give-back revokes: at `merge <pr> --confirm` in the cloud, when no `cs-build` role tag proves the role, the guard reads the lease again and refuses if this session no longer holds it. The recorded role file alone is not enough on that path. (The refuter: without this, the plan's "given back → refuse" row is true for `--role` only.)
3. `role_proof_hit` reads the lease in the hook's cwd toplevel. No `dir_before_segment`, no new `session_id` parameter: the holder is `remote_session_id()`.
4. The confirm arm reads the lease that matches the role: a batch-runner confirm reads `lease/batch-runner` only (at most 4 git starts, inside one 10 s budget), never "any hat lease in the repo". A standing role reads the `STANDING_HOLDERS` names, unchanged from main (the plan's A3).
5. The lease arm sits outside the `if own_id and transcript:` block, so a lease-only cloud session with no get_session record is still judged. The first red case's fixture has no get_session result in its transcript.
6. Records say plainly: the guard arm is built; nothing takes the lease at session start until part 3; whether the cloud classifier allows `lease take batch-runner` is unmeasured (name the measure: run it once in a cloud session and record the verdict). No allow entry is added here.
7. An unread remote stays "no proof" (fail closed), as the plan says. No refusal text names `lease take` or `--role` as the remedy for the forbidden act (rule git-remedy-never-names-target).
8. Out of this PR, each named in the record so nothing is dropped silently: the local half; the role file, launcher and self-role-claim (part 3); removing the tag proof (part 3, the plan's Q7); the grant text that names tags (part 3, the plan's Q2); a guard on `lease lift` (Q5); local lanes and lane checks (Q9).
