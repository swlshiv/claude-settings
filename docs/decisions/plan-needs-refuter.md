# Records in the plans home need a refuter line

## The ruling

Ruling: coordinator, 2026-11-06 12:37 CST, pick a. The owner may rule otherwise.

Ruling: coordinator, 2026-11-06 12:56 CST, amended by owner item 282 b (via coordinator, 2026-11-06 13:12 CST): the line's word is "refuter". The Refuter line's role must name the refuter role in `hooks/guard_core.py` (`REFUTER_ROLE`, value `refuter`). The check reads `REFUTER_ROLE` from `hooks/guard_core.py`, never a copy. The role is the first word after `Refuter:` (and any `**`), compared case-insensitively. Where `hooks/` is missing or the import fails, the check prints unknown and exits 2.

Each record in the plans home carries a line at line start:

`Refuter: <role> <model>, <date>, <verdict>`

The line may be bold: `**Refuter:** <role> <model>, <date>, <verdict>`. A record is a `.md` file that sits directly in the plans home (layout kind `plans`).

## The check

Check: `lint/check_plan_refuter.py`, run in CI on pull requests.

- It judges only the records in the plans home that the range adds. Records already on main are not judged.
- It reads each file as it stands at head. A `Refuter:` line that the range adds and then removes again does not count.
- A file in a subfolder of the plans home is not judged.
- A `Refuter:` line inside a fenced code block does not count. Nor does one mid-line.
- A `Refuter:` line counts only if the first word after the colon (and any `**`, with spaces between) is the refuter role. A `<...>` placeholder, a planner or reviewer role, and a longer word that starts with the role do not count.
- A base it cannot read gives unknown, never a pass.

## Limits

A record that the range only modifies, such as one rewritten in place, is not judged. Only an added record is. A line that opens with a triple-backtick code span, with backticks later on the same line, opens no fence. It never counts as a `Refuter:` line.

The check reads the word, not the writer. Guard `refuter-line-unread` (`hooks/guard_search_claim.py`, `refuter_line_hit`) closes the rest at commit time.

- Mistake: an orchestrator types or dictates `Refuter: refuter <model>, <date>, <verdict>` with no refuter behind it. On 2026-12-12 a dictated line with the wrong date passed the check.
- Harm: triage reads the plan as vetted, and a lane builds from it (the harm under Guard need).
- Form (the coordinator's design, 12 Dec 2026, no owner ruling): a line a commit adds ends with its run: `Refuter: refuter <model>, <date>, <verdict> (run <agent id>)`. Other words may follow. The agent id is in the refuter's Agent result, and is the task id of its notice. `lint/check_plan_refuter.py` `run_id` reads it.
- Rule (owner asked for this guard, 14:10 CST Dec 12, 2026): a Bash `git commit` whose staged change adds a Refuter line to a plan in the plans home is refused unless the run it names is a refuter run of this session that finished on the line's date in US Central time and gave the line's verdict word. Nothing else picks the run: no plan name, no newest run. A line with no run id is refused. One run id on two plans in one commit is refused, and so is one that HEAD's plans home already gives another plan on a Refuter line (a plan the change moves is no second plan). The refusal prints, newest first, the line each finished refuter run of the session gives, so a session copies a line and never types one from memory.
- The verdict word is the first word of the report's first line, past markdown marks and a `Verdict` label in any bold form (`**Verdict:** x`, `**Verdict**: x`, `Verdict - x`). A first line that is only the label (`## Verdict`) gives the first word of the next non-blank line.
- A foreground run finishes at its result, a background run at its task-notification. The notice is keyed by its task id, the agent id, so a refuter resumed by a message finishes again; either finish may back a line. An agent's commit reads the parent session's transcript. A run before a compaction counts: the transcript keeps its records.
- Passes with nothing printed: a claim a parent of the commit holds (HEAD, and MERGE_HEAD or CHERRY_PICK_HEAD when the commit closes a merge or cherry-pick); a plan moved with its line (git's rename detection, or a plan the same commit deletes that held the line); a commit that adds no such line; a commit with no checkout, no HEAD or no readable staged path, which adds no row; a plan the commit takes from disk that cannot be read. The claim is the line through its verdict word, whitespace collapsed, so a rewrap that moves the verdict onto the next line or two, or an edit of the words after the verdict, is the same claim.
- Fails open, with one stderr line `refuter-line-unread check failed open`: a call with no session transcript, a transcript that cannot be read, and any failed read: the layout, a staged plan, the grep of HEAD, the lint modules. Unknown is not clear. An override lifts the rule.
- Not judged: a line that reaches the repo with no `git commit` in a Bash call, and a refuter run in another session (it backs no line here).
- Cost: a Bash call with no word `commit` pays one regex and nothing else. A commit pays one layout read per checkout and the checkout and numstat reads the red-run check makes. A commit that adds lines to a plan in the plans home pays two to three `git show` reads per plan, one more `git show` for each of MERGE_HEAD and CHERRY_PICK_HEAD the checkout holds, one `git rev-parse` per checkout to find them, and one read of the session transcript when the plan adds a Refuter line. A line that a finished run backs pays one more `git grep -F` of `(run <id>` over HEAD's plans home, and one rename read when that finds another plan. No file, log or timer.

## Guard need

Risk kind: likely risk. Per `building-guard-needs-incident` (a guard names the mistake it stops):

- Mistake: a lane builds from a record that no refuter read. Triage then reads the record as vetted.
- Harm: the build rests on a record that no one has judged.

## Why

A plan built with no second read is a claim with no proof (checks-and-balances audit, 2026-11-06). Protects: a lane's plan has a second read on record.

## Cost

Two git processes to read the range, and one more per judged record (unmeasured). No file, timer or log.

## Done check

The red cases in `lint/test_check_plan_refuter.py` are the Done check. An added record with no `Refuter:` line is flagged. The same record with the line passes.

Kind: build
Plan: docs/decisions/plan-needs-refuter.md#the-ruling (all)
