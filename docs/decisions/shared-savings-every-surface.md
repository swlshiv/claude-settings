# Every check surface uses the same three savings reads

## Why

Some surfaces have strong checks (the question box, the waiting page, agent spawns, drafts and merges, the model judges) and others have prose only. They do not all use the owner's shared-savings idea (decision `shared-savings-mandate`), so the plumbing is unevenly mechanized. The owner, 13:37 CST Dec 6, 2026: "some parts of the plumbing of our repo have such strong and good checks (pre tool question use, page, agent spawns, drafts, etc, ai judges, etc) but they're not all using one shared savings concept (my core top thing) nor concepts page and so it's so unevenly mechanized". The three reads below are the lane's design, answering in part Undecided item 4 of `shared-savings-mandate` ("What is the mechanized form?"); the owner's own rulings are the numbered list under Ruling.

## The model

Three reads. Each surface calls them at its own moment. Nothing runs on every tool call. A read that cannot run prints "unknown" and never passes as clear.

1. **Read A, prior work, by depth.** One tool, `bin/item-search`, with a flag that searches every source in one bounded run: pull requests in every state, branches including `archive/*`, commit messages, decisions, debts, notes, concept pages, the glossary, the roadmap ref and the child-repo list. It prints `sources searched: N/N` first and again before its existing last line, with at most 100 hit rows between. A `Prior work:` line passes only after that run in the session, with words that share roots with the brief. One keyword hit or a bare name does not pass. The model is `handoff-unread`, which enforces what a session read, not that it said so.
2. **Read B, a ruling with a home.** A ruling, grant or premise a session leans on must resolve to a record by id. The question box and the handoff both use one id reader. Which reader is the one home is open (Open, 1).
3. **Read C, the concept index.** Every decision is a member of a concept page. A lint in `hook_catalog.py --check` fails a decision on no page. Measured by the lint on the S1 branch at 16:13 CST Dec 6: 23 of 301 decisions on no page (the coordinator's 13:39 CST read was 25 of 300), among them `check-before-add`.

Homes are remolded, not added: Read A in `lint/search_claims.py` behind `bin/item-search` (the prior-work verdict moves out of `hooks/guard_merge.py` into it); Read C in `lint/hook_catalog.py`; the concept page is `docs/concepts/shared-savings.md` (ruling 7).

## Ruling

Lane's design, kept by the owner (item 1131): Every check surface calls the same three reads at its own moment: prior work by depth, a ruling with a home record, and the concept index. The owner ruled seven points, relayed by the lane from his question-box answers on Dec 6 2026 between 13:59 and 14:06 CST:

1. Depth and indexing go together, atop the step `cite-resolver-one-home`, which is reworked rather than dropped. His words: "i mean probably the resolver step just needs reworking doesn't it? it should be depth and indexing atop".
2. Rewrite decision `premise-format` so a `[ruling]` premise needs a resolving home. Option "Yes, rewrite it".
3. The grant-ask check waits for a planner. His words: "send a planner first on this". Done: the plan and its refuter are in the lane's notes (side-session-notes, `even-mechanization-plan.md`); the plan found a repeat of a fact-fix over-ask is already caught while the ruling `own-fact-fix-needs-no-grant` is open, and the refuter found that catch ends when the step lands.
4. Relayed by the coordinator, owner 13:51 CST Dec 6: "agreed it ought to be templatized and frankly it's a one time run into being saved especially once we have PRs proprerly tagged in the past + our prose records properly sorted too like this can only be faster and more efficient over time". The coordinator's reading, not confirmed by the owner: one templated form for every repo, and a saved index of hits that later runs reuse and top up.
5. Grant asks: file the ruling `own-fact-fix-needs-no-grant` in a decision record and widen `past_rulings` to read CLAUDE.md rule sentences. No new refusal rule. (Owner pick "Record plus wider read", question box, Dec 6 2026.)
6. The saved index is one per repo and holds repo text. The lane's pick, after the owner rejected a premise that private text must stay out: "if it's not secrets/environment stuff it's al fair game" (owner, question box, Dec 6 2026). Secrets and environment values stay out, and so do the email, phone and postal data that decision `waiting-data-in-repo` refuses (`public-paths-no-scrub` points to it). Where the index lives is a build detail the slice measures.
7. The page `docs/concepts/shared-savings.md` is created, after the Haiku audit (4446 pull requests in every state, 2718 working-tree files, 7471 roadmap-branch files, 335 ruled records, 34,276 owner turns) found earlier work on parts of the idea but no cross-surface model. Step `craft-book` (shivpedia) is closed as replaced by the practice records plus the page; the step edit goes to Triage. (Owner pick "Create page, close craft-book", question box, Dec 6 2026.)
8. Ruling `own-fact-fix-needs-no-grant` (owner, 13:47 CST Dec 6, 2026, typed in the Lucidity lane's chat, relayed by the Coordinator: "u shudnt have needed to ask?" and "the fact u had to ask is a gripe for coordinator"). The Coordinator's reading, filed as relayed: a factual correction of a record line that is false against main, citing the proving commit, needs no grant. The stale-decision protocol (`outcomes-stale-decision-protocol`) covers a rotted argument, not a false status line. S5 is its home here; the step is `fact-fix-not-a-grant`.

   S5 built (lane `grant-asks-read-claude-md`): `past_rulings` in `hooks/question_form.py` (`_claude_md_lines`) also reads each rule sentence (the text before a `<!-- rule:<id> -->` marker) and each Standing grants bullet of `CLAUDE.md` and `.claude/CLAUDE.md`, as candidates `claude-md/rule-<rule id>` and `claude-md/grant-<name>`. No new refusal rule. The over-asks it stops are the 13:13 and 13:47 CST Dec 6 ones. Cost: at most two file reads inside a call that already makes a model call; no file written. Measured on this repo's tree, Dec 11 2026, three grant questions (n=3): the right Standing grants bullet ranked 9, 9 and 68 of the 1256 to 1457 candidates that share a word with the question (about 1,700 before the share filter). Test: `case_past_rulings_reads_claude_md_rules_and_standing_grants`, red on the old reader (2 checks fail), green now.

## Slices (each red first, on a named old commit; one PR each, draft until reviewed)

| Slice | Change | Stops (measured) | Cost |
|---|---|---|---|
| S1 `concept-index-lint` | Read C lint plus the 23 placements in the same PR; a repo with no concept pages is not subject (opt-in, tested) | 23 of 301 decisions on no page, measured by the lint at 16:13 CST Dec 6 | CI read, no hook |
| S2a `prior-work-search-depth` (merged, PR 4530) | Read A in `bin/item-search`, the spawn check (`hooks/guard_brief.py` `spawn_search_check`) reads the run, remolds step `cite-resolver-one-home`; a full run starts at most five processes (the tool and four child reads) and writes no file | 304 spawn denials on presence only; one-keyword passes | at most five processes per full run (measured Dec 10, 2026) |
| S2b `prior-work-search-depth` | The per-repo saved index (ruling 1): `<git folder>/prior-work-index.json.gz`, the commit messages of every ref and the roadmap lines (steps and ruled store), keyed by the ref tips; written only when a session runs `bin/item-search --prior-work` and the index changed, and holds committed repo text only, never the environment or an untracked file (ruling 6, decision `public-paths-no-scrub`). Pull requests stay a live `gh` read: GitHub holds their state, not the repo. `PR_LIMIT` is 1000: GitHub search returns at most 1000 rows whatever `--limit` says (measured Dec 11, 2026: `gh pr list --state all --search a --limit 5000` printed 1000 of 4657), so the old 5000 never fired; a read of 1000 rows prints `unknown` | the full read of every commit and roadmap line on each run | warm run, refs unmoved: 2 processes (`gh`, `git for-each-ref`), no file written; new commits add `git log` and `git rev-list --count`, a moved roadmap ref adds one `git grep`, and the index is written once; a first run starts every read and writes it. `lint/test_item_search.py` proves each count |
| S3 `ruling-premise-home` | A `[ruling]` handoff premise whose Source does not resolve is refused; edits `premise-format` (ruling 2); is Triage's step `handoff-ruling-guard` | the 13:13 CST over-ask | file reads on a handoff write |
| S4 `prior-work-at-answer` | The question box reads Read A and folds `past_rulings` into it | no prior-work read at answer time | one transcript read per question |
| S5 `grant-asks-read-claude-md` | Record the ruling `own-fact-fix-needs-no-grant`; `past_rulings` reads CLAUDE.md rule sentences and Standing grants bullets (ruling 5) | the 13:13 and 13:47 CST over-asks | one file read inside a call that already runs; measure rank among about 1,700 candidates |
| S7 `question-reaches-writer` | A box from a non-writer session is refused unless the same turn sends the question to the page writer or the parent; calls `page_writer_id` (`lint/_transcript.py`), adds no resolver | two lanes missed it at 13:55 and 13:57 CST | no process; reads the transcript at the box |

Left to existing steps, not slices here: tool pins wired into CI (steps `tool-pins-wiring`, `pr-3968-tool-pins-run-the`); `bin/ci-job` has one writer at a time, in the order the tool-pins step, then `ci-job-runs-remote-cites` (draft PR 3551 was closed on the owner's page pick, item 1007). Whether the question vetting checks that Goal, Gain and Lose are true is step `option-cost-read-from-code`.

## S4, the question box (built)

The mistake it stops: a question reached the owner that a settled pull request, branch or ruling already covered, because the box read no prior-work run. `call_judge.py` now refuses an AskUserQuestion box (rule `prior-work-at-answer`) when the session transcript holds no `bin/item-search --prior-work` run that backs the box's words, read by `prior_run_gap`, the spawn guard's own reader. The words are the box less the form's labels (Goal, Problem, Based on, Departs from, Gain, Lose), so a run of label words backs nothing. The one transcript reader is `search_claims.prior_gap_in_transcript`, which the spawn guard and the box both call. The ruling read stays the second step of the same vetting: `past_rulings` feeds the judge after the run check passes, and slice S5 widens its sources. The check covers the chat box only: a question relayed through the page writer holds no run in that session's transcript, so the page write is not refused. A missing or unreadable transcript allows, with one stderr line.

Cost: at most one read of the session transcript per question of a box, from its end, stopping at the first run that backs; the agents' transcripts are read only when the session's own leave it unbacked. No process, no file written. Test: `case_question_box_prior_work_reads_the_transcript_once` in `hooks/test_call_judge.py`; red on the old box: `case_question_box_prior_work`.

## Open (a pick for the owner)

1. The one id reader for Read B: `cited_rulings` over the `past_rulings` index, or `citation_problem` with a git read for ruled-store ids. The refuter found `citation_problem` reads only `path::name` and that the `past_rulings` index is filtered open entries only, so a valid id can fail it.

## The cost

This record adds Markdown only. Each slice states its own cost in the table and proves it by a test. Nothing here starts a long-lived process, writes a log, or runs on every tool call.

Kind: process
Home: rule:building-one-home-per-capability
