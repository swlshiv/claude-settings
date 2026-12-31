# Fill silent when a step cannot be read

**What.** A brief with a `Step:` line and no `PR:` line gets no fill when its step cannot be read here. That happens on a cloud start on another repo, with no checkout, or with an unreadable record branch. The fill raises, so the brief stays as typed. One stderr line is the only output. No "unknown" line and no safe-default notes are added.

**Where.** `skills/project-ops/scripts/brief_from_step.py`, `start_fill`, near lines 629-660: the raises at 644-646, 649-652 and 655-656. `hooks/guard_inject.py`, `fill_brief`, near lines 322-327 (the source-repo gate and the `start_fill` call) and 351-352 (the stderr line). Line numbers are as at `lane/brief-fill` 281bd830b1d.

**Decision.** `lane-brief-from-step` (the brief tool's fill rule). Its section "Fill it in" says a missing part is noted inside the brief. The code adds no note in this case, so the code does not match that line.

**Retire.** `hooks/test_guard_inject.py`. It needs a case: a `Step:`-only brief whose step cannot be read gets an "unknown" line. No such case exists yet.
