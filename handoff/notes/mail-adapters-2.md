Changed options for the adapter question (replaces the options in mail 092132abf3d3)

A refuter (run ac0bae80abca9034c) read the pick and said revise. Please use these options on the page item, not the earlier ones.

Goal: work in any repo or tool keeps working when an outside tool changes or is replaced.
Problem (goal): the adapter pattern is enforced only for shell tool names in claude-settings, and how far to widen it is his choice of goal.
Based on (read): skills/compliance-check/SKILL.md:47 on main 64246a5e0c lists the groups, and none covers adapters.
Based on (read): lint/_transcript.py on main already holds a shared reader of Claude's session record, and 11 hook files still read that record on their own.
Based on (ruling): portable-own-features, 09:12 CST Nov 13, "translatable across systems". Its step is dropped.
Refuter: ac0bae80abca9034c
Departs from: the adapter check covers shell names in one repo. It would add exact checks here, a listing for every repo, and a plan for leaving Claude.

Options:
a. Exact checks here, a list elsewhere, a plan for leaving Claude (recommended). A test here fails when a new file reads Claude's session record on its own. Compliance-check lists, with no grade, the outside tools that a repo calls from many files, tried on two repos first. It also says "no standard yet" for a kind of repo that no group covers, and compares Claude's tool names with our tables when run here. A roadmap step holds the plan. Gain: new work is steered with few false alarms. Lose: a new Claude tool is found only at the next compliance run, and hooks still work only with Claude Code.
b. All of a, and build the move off Claude's formats now. Gain: ready for another platform soonest. Lose: working guards are rewritten with no second platform to test against.
c. Leave it as it is. Gain: nothing new to maintain. Lose: new repos and tools repeat the same scattered names.

Why it changed: "called from several files" is often normal code, so a graded check would raise false alarms and turn strict runs red in child repos. A notice at every Stop would flag tools that other files already handle.
