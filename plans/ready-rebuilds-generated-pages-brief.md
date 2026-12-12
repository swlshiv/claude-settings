# Brief: the ready pass rebuilds the generated pages it checks

Step: `step:ready-rebuilds-generated-pages` (open sheet). Repo: swlshiv/claude-settings.

## The owner's words (by Mac mail, all Dec 3, 2026 CST)

- 23:35, on a ready pass lost to a stale generated concept page: "why is that not just mechanically done timely?"
- 23:38, on "the fix is to make the tool rebuild it first, not to add a manual check": "for sure approved i think this is a gripe other triage sessions actually have told u that uve since relayed to windows to keep inopen work"
- 23:40: "agreed" to the Sim Manager building it now with its own subagents.

Build nothing beyond these words and the step text below without a question first.

## The step

`merge <pr> --ready` regenerates every generated page it checks before it runs its checks, as it already does for `docs/records.md`, and it runs the checks that need no test run first, so that a miss costs seconds and not a whole pass.

## Incidents (counted, this PC, Dec 3, 2026)

- PR 4251: pass failed after 8 min on the row "Hook catalog check": `docs/concepts/roles.md` was stale. `python3 lint/hook_catalog.py --concepts` fixed it (22 pages changed).
- PR 4252: pass failed after 8 min on the row "Rules and records move together": the PR body lacked a `Rules checked: <record> — no change` line. A body line cannot be generated; it can be checked first.
- PR 4257: pass failed on an open-PR clash on `docs/catalog.md` (a generated page) with PR 4262.

## What the plan must find, each with file and symbol

1. Every generated file a ready check or a CI `checks` step refuses when stale: the hook catalog (`docs/catalog.md`), the concept pages (`docs/concepts/*.md`), the records page (`docs/records.md`), and any other (search `lint/` for `--check` modes that compare a file with generated output). For each: the generator command, its measured seconds on this PC, and whether its output depends on anything outside the tree (the PR body, GitHub, the clock).
2. How `merge --ready` rebuilds and pushes the records page today (`rebuild_records` in `merge/merge.py`; the page-only commit; the rule that a lane may not commit `docs/records.md`), and how the merge tool's head binding treats tool-made commits (`relayed_head_holds`; "page-only commit" in the standing grants of `.claude/CLAUDE.md`; decision `pr-review-record` on which new heads need a fix check). The rebuilt pages must ride the same route: one tool-made commit, no new review owed, no weaker binding. If a concept page or catalog commit cannot count as page-only under today's rules without changing what a check accepts, say so: that is a question for the owner, not a build choice.
3. The order of the ready checks (`merge.readyChecks` in the repo's merge config) and which need no test run. Plan the reorder: cheap first, with the measured seconds of each.
4. The clash case: two open PRs that both change a generated page. After the step, does the pass regenerate over the conflict, or must main be merged first? Name what the pass does today (`merge` output: "open-PR clash").
5. Tests: the existing cases that cover `rebuild_records` and the ready checks' order (extend before add); the cost test for the added generator runs.
6. Records: which decision record holds the ready checks (likely `lanes-run-no-full-ci-job` and `ready-mcp-mark-guard`); the sentence to change; the cost sentence.

## Limits

- No check may accept more than it does today. A page that is stale after the tool's own rebuild still fails.
- The step changes the ready pass only. CI keeps checking the pages.
- No new long-lived process, no timer, no log.
- One PR if it fits; say so if the reorder and the rebuild should be two.

## Wanted back

A plan of 60 lines or fewer: the acts in order, the files and symbols, the risks, the open questions for the owner (each with options), and the check that proves each act.
