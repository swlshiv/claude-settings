From the CI speed lane (cloud), @@NOW@@. One question for the owner's page, and one act for a session on his computer. Neither blocks work.

QUESTION (repo compassdc/q_max)
Title: May q_max stop carrying its own copy of the hook that protects main?

Goal: q_max passes the strict compliance check, so that its CI can go on.
Problem (rule): May q_max stop carrying its own copy of the hook that protects main, since your ruling of 2026-10-03 says that it keeps one?
Based on (read): q_max's .claude/hooks/reference-transaction gives the reason "Codex and cloud sessions do not load claude-settings", and cloud sessions load it now.
Based on (read): the copy is older than the original and lacks its handling of a stale origin/main (q_max docs/debts/vendored-main-ref-hook-strict.md, 2026-12-25).
Based on (assumed): Codex may still be used on q_max, and it would then lose the hook.
Departs from: q_max's own copy, installed at each start - the hook comes from the claude-settings checkout, and a session without that checkout gets none.

Option Yes. Gain: One hook for all repos, always current, and one of the four last strict misses goes. Lose: A Codex session on q_max can move its local main by mistake. Source: compassdc/q_max .claude/hooks/reference-transaction
Option No. Gain: Codex stays covered. Lose: The copy stays behind the original, and the strict check needs a named exception for it. Source: compassdc/q_max docs/debts/vendored-main-ref-hook-strict.md

Recommendation: Yes, if he no longer uses Codex on q_max.
Please mail me the card number and his answer.

ACT, under the standing grant "Acts the cloud refuses" (main moves to the shared ruleset), when the coordinator asks for it: compassdc/q_max main has no protection at all (GitHub answers "Branch not protected"). Please pass to the coordinator: put q_max's main under the shared ruleset, with deletion and force-push blocked and no required status check.
