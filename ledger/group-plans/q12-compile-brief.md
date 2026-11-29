# Brief: compile lease take when git cannot be read (Sim Manager decision, 11:10 CST 2026-11-25)

Owner 11:08 CST: "make a decision, share it with a refuter, reanalyze, and whatever is the pick im good with". Read only. Edit nothing. No git fetch or git write. Message no session.

Question (group 6 A4 compile-queue, crosscheck A6.6): a compile lease (`lease/compile-<host>-<n>`, in the git lease family PR 3883 landed on main as fdad36824b) caps how many compiles run at once on a machine. When git cannot be read (offline, network drop, origin down), does a compile take (a) grant or (b) refuse?

Sim Manager's decision: (a) grant, for the compile kind only, with the local load brake still applied. Reasons:
1. The compile lease guards machine load, not data. A wrong grant costs a slow machine; a wrong refusal stops every build while offline, with no recourse until the network returns. Owner 10:48 CST: "nothing should ever be dependent on only one form of system ... fail on another with no recourse".
2. The load brake already counts a read error as normal (decision machine-load-brake, "A read error counts as normal"); debt build-disk-guard Retire bullet 2 argues the same.
3. The load brake reads local load (1-min and 5-min averages), which needs no git, so a granted take still meets a local cap.
4. The rule "a failed read stays UNKNOWN and refuses" (CLAUDE.md git-red-main-reverts) governs reads of main's CI state before a merge, where a wrong pass can ship red code. It does not govern a local resource cap.
5. The triage lock refuses on a failed read (role plan :44) because two triage sessions writing the same records loses work. Two compiles at once loses none.
Each granted take on a failed read prints one stderr line naming the failed read.

Read: /Users/shivinate/Developer/claude-settings-group-plans/group-6-plan.md (:26-:62) and group-6-refuter.md; claude-settings origin/main (`git -C /Users/shivinate/Developer/claude-settings show origin/main:<file>`): hooks/lease.py, docs/decisions/lease.md, docs/decisions/machine-load-brake.md, docs/debts/build-disk-guard.md, CLAUDE.md rules git-red-main-reverts and verification-report-unknown-reads.

Refute the premises and look for a simpler route. One verdict: STANDS, STANDS WITH CHANGES (list), or FALLS (give the better pick). Cite path:line. Cap 25 lines.
