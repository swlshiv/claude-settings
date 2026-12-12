# Plan: tag claude-settings PRs backwards in sets of 100 with a Haiku agent

Owner idea (page item 1005, 23:56 CST Dec 5, 2026; ruling own-1005-none-haiku-tags-prs-windows, step ledger-tag-prs-haiku-sets-of-100, origin/roadmap 9db323552d): "using a haiku agent we can start slowly working backwards in sets of 100 prs for claude-settings to start tagging them (windows session would do it not us btw)".
Triage asks (mail 7ee4fd7ba02f): (1) what a tag says (its reading: does the PR hold lost work), (2) where tags are kept, (3) how a sample of Haiku tags is checked, (4) whether merge --ledger is used or left alone.

Read first: `merge --help` (00:06 CST): `--ledger` with `--reviewed --live FILE --verdicts FILE` writes the lost-work ledger; the verdicts file is tab-separated with header `PR, verdict, kind, step, head, reason`, one row per sorted PR. `--reviewed` lists OPEN PRs only.

## Sim Manager's draft plan
1. What a tag says: one row per PR in the existing verdicts columns, so nothing new to learn.
   - PR, head (from REST, not Haiku).
   - verdict: `landed` (merged), `lost` (closed unmerged and its change is not on main), `superseded` (closed unmerged, a later merged PR carries it; name it in reason), `dropped` (closed on purpose: owner word or a withdrawn plan).
   - kind: normal, docs-only, delete-only (from the files list).
   - step: the step or lane slug the PR served (from body, title, branch), or `none`.
   - reason: one short plain line.
   REST supplies state, merged flag, head and files; Haiku judges only verdict for closed-unmerged PRs, kind, step and reason.
2. Where kept: on the record branch (origin/roadmap), one file per set: `pr-tags/<newest>-<oldest>.tsv`, same header as the verdicts file. Not on main: no PR per set, no CI.
3. Sample check before trust: set 1 is checked by a Sonnet Audit Explore re-tagging 20 of its PRs blind; later sets 10 each, random. A set passes at 90% agreement on verdict and step; else it is redone with the disagreements named in the brief. Any `lost` row is checked by Sonnet always (it is the one that matters).
4. merge --ledger: left alone. The tag files use its verdicts format, so the `lost` rows can feed `--verdicts` later without code change. No change to merge.py.
5. Pace and cost: one set per Windows session turn when the machine is quiet; ~2 REST reads per PR (pull, files) = ~200 per set, under the 5000/h API budget; one Haiku agent plus one Sonnet audit per set. Unmeasured: Haiku time and tokens per set; set 1 measures it.
6. Agent type: the owner named Haiku. The spawn-judge guard requires Sonnet for an Explore that judges meaning, so Haiku runs as the `claude` agent type with `model: haiku`, read-only by brief; if a guard refuses that, bring it back.

## Refuter result (a589741031334c32b, opus, 00:07 CST Dec 6)
# Refuter on PR tags plan

## Brief, word for word

Read only C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\pr-tags-haiku-plan.md (the owner's idea, triage's four questions, the read of merge --help, and the Sim Manager's draft plan). Try to refute its premises and find a simpler route. You may read the repo at C:\Users\ShivamSemwal\Clones\claude-settings (main) to check a premise: for example whether a lost-work ledger or verdicts file for closed PRs already exists (docs/, merge/merge.py `--ledger`), whether origin/roadmap is the right home, and whether the four verdict values fit what --ledger expects. Give one verdict, AGREE or REVISE with the changes, in 10 lines or fewer.

## Plan, word for word

REVISE

1. **Fails: "the `lost` rows can feed `--verdicts` later without code change."** The ledger only sorts the verdict words `keep`, `rebuild` and `close` (`merge/merge.py:8578`). It only makes rows for open lane PRs and for branches (`merge/merge.py:8460-8470`, `8617-8629`). A closed PR never gets a ledger row. A row with the word `lost` would just be dropped as unsorted, with no warning. Using the same header makes the file look compatible when it is not.

2. **Fails: there is "nothing new to learn" and no existing home for these tags.** Closed PRs already have status labels: `status:wrapped`, `status:superseded`, `status:dead-end` and `status:unknown`. One rule sets them (`pr_status`), run by `merge --audit-prs --labels --status` (decision `pr-ledger`, `### Status labels`). The plan's `landed`/`superseded`/`dropped` words duplicate that set. Use the status words in the tag file, plus `lost` as the one new word.

3. **Gap: owner question 37 (08:52 CST Dec 2) is not cited.** It ruled that PRs closed before Nov 14 stay `status:unknown`, and that the label-write gate stays closed. Working backwards past Nov 14 reopens that ruling. The plan should say that item 1005 changes question 37, and record the change in `pr-ledger`.

4. **Gap: open PRs have no verdict word.** The step says "open and closed", and the newest 100 include most of the 88 open PRs. For open PRs, use `keep`/`rebuild`/`close` with the live 12-character head. Those rows then do feed `--verdicts` as they are.

5. **Simpler route: Haiku should not judge kind or lost-vs-superseded.** `merge --audit-prs --labels` already gives every PR's type from `git diff`, using bulk reads and no `pulls/N/files` call per PR (`pr-ledger:167`). That cuts the plan's ~200 REST reads per set to about one list read. Whether a PR's change is on main is a git question (pull head fetched, then a cherry or patch-id check). Merged PRs need no Haiku call at all. Haiku then judges only step and reason, for closed unmerged PRs.

6. **Holds:** keep the files on origin/roadmap (the record branch, not main, no CI), use the Sonnet sample audit, have Sonnet always check `lost` rows, and leave `merge.py` unchanged. Unknown: whether the guard accepts the `claude` agent type with `model: haiku`. The plan already says to bring that back if refused.

## Taken (00:08 CST Dec 6, the Sim Manager's pick, not an owner ruling)
REVISE taken: closed PRs use the existing status words (wrapped, superseded, dead-end, unknown; decision pr-ledger, rule pr_status) plus `lost` as the one new word; open PRs use keep/rebuild/close with the live 12-char head (those rows feed --verdicts as they are); kind from `merge --audit-prs --labels` and on-main from a git patch-id check, not Haiku; merged PRs need no Haiku call; Haiku judges only step and reason for closed unmerged PRs. Item 1005 reopens owner question 37 (08:52 CST Dec 2: PRs closed before Nov 14 stay status:unknown; label-write gate closed): needs his word.
