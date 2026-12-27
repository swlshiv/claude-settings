# Spec: the owner's typed override lifts two of the four hard limits

Step: typed-override-lifts-hard-limits. Repo swlshiv/claude-settings. Base: origin/main at b56a04a52f.

Ruling `own-override-lifts-two-never-stay` (roadmap/rulings on origin/roadmap): owner, 2026-12-26 14:34 CST, page card 1409, option a. The typed override lifts the git-location-variable limit and the role and model guards. The kill of pid 0, 1 or -1 and the worktree-home guard stay never lifted. It changes his rulings of 2026-10-18 15:34 and 16:25 CDT in docs/decisions/owner-override.md, "Outside every override".

## Wanted behaviour

Lifted by an override the owner typed himself (one-act, timed, blanket, or for the named rule):
1. A shell command that sets a git location variable (rule git-env-set-refused; `git_env_command_hit`).
2. The role and model guards: the no-model refusal of agent-role-model, the floor (`floor_call`), roles-third-round-steps-up (`step_up_hit`), builder-test-edit (`builder_shell_test_hit`), the other role write guards (`role_write_hit`), and the settings write that moves the model cap (`cap_change`, `cap_change_parts`, `cap_moves`).

Still never lifted, by any grant:
3. A kill of pid 0, 1 or -1 (`kills_group_pid`), alone or in the same call as a lifted act.
4. worktree-home (`worktree_home_hit`), the same way.
5. A frozen path that is not opened today (`is_frozen`, `frozen_write_hit`), and `pin_hit`. Unchanged.

Still shut to a relayed override: groups 1 and 2. `.claude/CLAUDE.md`, "Relayed yes", says the vetoed rules and the role guards stay shut to any relay, and this ruling is about his typed words. A grant that `override.grant_relayed` made must therefore not lift 1 or 2. Relayed grants keep lifting what they lift today.

A call that mixes a lifted act with an act of 3 to 5 is refused, and spends no grant. A refusal of 1 or 2 now prints the override line (`override.offer`), not `NO_OVERRIDE`.

## Files

hooks/guard.py `never_lifted` and its caller near `set_override_veto`; hooks/guard_core.py `refuse`, `set_override_veto`; hooks/override.py `grant_relayed`, `offer`, `NO_OVERRIDE`; hooks/guard_model_cap.py; hooks/guard_agent_spawn.py. Tests: tests/guard/s36421-override.py, tests/guard/s21304-diff.py (`flag_never_lifted_case`), hooks/test_local_time.py, hooks/test_guard.py. Mutants: hooks/mutate_guard.py near "THE VETO AND THE TAKE". Records: docs/decisions/owner-override.md, agent-model-cap.md (near line 158), .claude/CLAUDE.md "Relayed yes".
