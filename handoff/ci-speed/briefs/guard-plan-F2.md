# Plan F2. compaction-audit: let some calls run while the audit agent works (stopped: goes against an owner ruling)

**The refuter's changes win over the plan where they differ.**

## protects

The same outcome as F1: no work on a handoff that may have lost rulings. The hold itself is his ruling:
- 12:24 CST Nov 30, 2026: "agree".
- 15:50 CST Dec 10, 2026: the hold fails closed, so the session just stops (recorded as a paraphrase).
- 2026-12-16 23:13 CST: keep the hold as is, option (a). That answered the same complaint: on Dec 11, 2026 owner-facing sends and merges waited from about 19:01 to 19:09 CST (note compaction-hold-refuses-sends).

## cause

This is no misread of a command. audit_hold_judge (hooks/guard_handoff.py, refusal at line 1286) refuses every guarded call but the named few while the flag reads `sent`, by design. It does not look at whether the owner typed something new during the hold, so his own request waits too. Note compaction-hold-refuses-sends already says that the owner rules which calls pass.

## change

None planned. Any change to which calls pass goes against the ruling of 2026-12-16 23:13 CST. F1 can go ahead without this answer.

## red cases


## bypass

Not planned.

## files


# Refuter: owner decides

- The stop is right. docs/plans/coordinator-duty-sheet.md:83 holds "Ruled: owner, 2026-12-16 23:13 CST: keep the hold as is, option (a)." Note compaction-hold-refuses-sends says that the owner rules which calls pass. Any change to which calls pass needs his word.
- The question is real but narrow. The Dec 16 ruling answered sends and merges that waited. The new fact is that the hold delayed a request he had just typed. Only the banchi mail reports this, and no refused line for it is in the lines file. The question must say "a session reports", not state it as measured.
- The question leaves out an exit he already has. A typed `override compaction-audit` lifts the next refusal of the rule, once (precompact-handoff line 63; AH_OVERRIDE in s43741). Name it in option (a), so that he can weigh what (b) adds.
- Option (c) rests on a false premise. It says that the guard "needs a new list of safe commands". The repo already has one: shell_reads_only and its word lists in hooks/guard_checkout.py:319-355. The real cost is its reach: git reads, ls, cat, head, tail, grep, rg and find only. Correct the "Lose" line, and tell him that Read and Grep already pass.
- Option (b) opens a bypass that the question does not name. A relayed message, a task notice or a hook text also arrives as a user turn. "When you type" must mean a record that the owner typed, or any agent notice would open the hold. The option should also say when the opening ends, for example with that one turn.
- F1 does not depend on this answer and can go ahead.

## simpler route

Ask with two options first: (a) keep the stop, with the typed override as the exit for an urgent request, or (b) a typed message opens the hold for that turn. Option (c) does not solve the complaint, because it still changes nothing for him.
