# Plan for the owner's approval: tag claude-settings PRs back one month, in sets of 100, with a Haiku agent

## Task brief (owner words, word for word)
- Page item 1005, 23:56 CST Dec 5: "using a haiku agent we can start slowly working backwards in sets of 100 prs for claude-settings to start tagging them (windows session would do it not us btw)".
- 05:56 CST Dec 6 (relayed by Triage): the Windows session does the tagging, claude-settings only to start.
- Page comment 12:42 CST Dec 6 (relayed by Triage, mail 78db02632d86): "I'd say in sets of 100 of CLOSED/DRAFT/OPEN PRs (so not just open) we go back in time I'd say one month? nothing further until then, and have them tagged and checked -- create a plan for my approval before starting".
- Earlier draft and its refuter: ledger group-plans/pr-tags-haiku-plan.md.

## Plan (revised after refuter a6ad36a0ef684673a, opus, REVISE taken 12:52 CST Dec 6; the Sim Manager's pick, not an owner ruling)
1. Scope: numbers created Nov 6 2026 to now, about #1290 to #4437 (REST: #1281 created Nov 5 22:21 UTC, #1400 Nov 7 09:37 UTC); about 3,150 numbers, issues included; main shows about 991 merged PRs in that span. Newest first, sets of 100, all states (open, draft, closed-merged, closed-unmerged). Nothing older.
2. The tag words already exist: the status labels of decision pr-ledger (`status:wrapped`, `status:superseded`, `status:dead-end`, `status:unknown`; rule `pr_status`). `merge --audit-prs --labels --status --since 2026-11-06` is a dry run (reads only) that gives each PR's word in one pass and marks each row a person must judge (`JUDGE: closed with no pointer: dead end or unknown?`). Merged PRs get no status label by that rule; open and draft PRs get none either.
3. Haiku judges only the JUDGE rows, per set: dead-end, unknown, or `lost` (closed, unmerged, change not on main by a git patch-id check), plus the step or lane the PR served and a one-line reason. Haiku runs as the `claude` agent type with `model: haiku`, read-only; if a guard refuses that, I bring it back.
4. Checked: set 1, a Sonnet audit agent re-judges 20 JUDGE rows blind; later sets 10 each at random; a set passes at 90% agreement, else it is redone with the disagreements named. Every `lost` row is checked by Sonnet. I read each audit verdict before the next set.
5. Step, reason and the full row of every PR (state, draft, merged, label) go in one file per set on the record branch, `pr-tags/<newest>-<oldest>.tsv`. No PR, no CI for the files.
6. Pace: one set at a time when the PC slot is free; set 1 measures time and tokens, reported before set 2.

## One question for you
Your 12:42 "go back one month" reaches Nov 6, which replaces question 37's Nov 14 floor (owner 08:52 CST Dec 2, pr-ledger :122, :144) for this month; I would rewrite those lines in pr-ledger on approval.
- (b, my pick) Labels: set `STATUS_WRITE_OPEN = True` (merge/merge.py; one line, a reviewed PR) and run the same sweep with `--write`, so each closed-unmerged PR shows its status label on GitHub. Gain: you see the tags where the PRs are. Lose: label writes on GitHub (only closed-unmerged PRs whose label differs; merged and open PRs get none; labels can be removed again).
- (a) File only: nothing written on GitHub; the tags live in the set files on the record branch. Gain: no write to GitHub. Lose: you see the tags only in the files.

Run nothing before your approval.
