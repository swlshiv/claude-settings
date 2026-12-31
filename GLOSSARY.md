# Glossary

This file gives each workflow thing one name. It holds only the terms that every repo uses. A
repo's own `GLOSSARY.md` holds its domain terms. A repo glossary never redefines a term that
this file defines.

Each row has the term, its meaning, its home and the names to avoid. The home is the rule or
record that defines the term. When a meaning changes, change the home first, then this row. Use
the term, never a name from its "Not" cell. `lint/check_glossary.py` fails a row whose home does not
exist. It also fails a new file path that uses a "Not" name. It fails a line that a change adds,
too, when an identifier, a rule anchor, a record slug or a hook message uses one. It never reads
prose. A "Not" name written `word (this sense)` retires only one sense of an everyday word, such as
`issue`. The check reads it in paths, anchors and slugs; a reviewer reads it everywhere else.

The form comes from the `domain-modeling` skill in
[mattpocock/skills](https://github.com/mattpocock/skills/tree/main/skills/engineering/domain-modeling):
one name for each thing, and a list of names to avoid.

The owner may use any word for a thing (`speak-one-name-per-thing`); the glossary gains no synonyms.

## Terms

| Term | Meaning | Home | Not |
|---|---|---|---|
| lane | The unit of work, and the session role that runs it. One isolated piece of work, with its own branch, worktree and lane PR. Its branch slug is its name. A lane runs it, local and cloud alike, under a coordinator or on its own. An agent is never a lane. | `rule:parallelism-own-lane-orchestrator`, `docs/decisions/lane-by-slug.md`, `docs/decisions/session-tiers.md` | `workstream`, `lane session`, `solo session`, `one-lane session` |
| batch | The lane PRs that join one integration branch and merge to main together. | `rule:git-integration-branch-merge` | — |
| integration branch | The branch that holds the commit of each lane in a batch. | `rule:git-integration-branch-merge` | `batch branch` |
| integration PR | The one PR of a batch that goes ready. Its CI run is the only CI run for the batch. A lone lane is its own integration PR. | `rule:git-integration-branch-merge`, `skills/ci-hygiene/SKILL.md` | — |
| stable branch | The branch that sessions and installers run from: `origin/stable`. It follows main: it moves to the head of each green push run or `schedule` run of checks on main (a manual run does not move it), and only fast-forward. | `docs/decisions/stable-branch.md` | `release branch` |
| main follower | The hook that makes each checkout listed in `<config dir>/follow-main.txt` follow its origin/main: a detached runner builds from the fetched commit, moves the checkout forward when it may, and runs that repo's `tools/after-main`. Not the refresh of the live pin, which installs these settings. | `docs/decisions/follow-main-checkouts.md` | — |
| generated index | The pages a script writes and nobody edits: the records page (`docs/records.md`), the catalog (`docs/catalog.md`) and the generated block of each concept page (`docs/concepts/`). After each push to main, CI writes all three to the orphan branch `pages`, each link absolute to main and each page naming the commit it was built from. Main tracks the first two nowhere, and each tracked concept page keeps its generated block empty; only the `pages` branch holds the text. Read a concept page there with `git show origin/pages:docs/concepts/<page>.md` (the `<page>` is the page's file name); `python3 lint/hook_catalog.py --concepts --out <scratch>` writes a local copy. Not the waiting page (see the `page` row). | `docs/decisions/records-index-at-merge.md` | — |
| breaking merge | A merge after which main's newest finished run is red. Its revert PR undoes it. | `docs/decisions/no-merge-onto-red-main.md` | — |
| revert PR | The lane PR that undoes a breaking merge's commit. It merges as an ordinary lane PR, with no flag on a known red. Once it is on main with its tree proven, main reads green and the red line stops (the revert lift, design reading R2 of that decision). There is no `merge --revert` flag, and none is to be added. | `docs/decisions/no-merge-onto-red-main.md` | — |
| carried red | A merge onto a red main whose run adds no new red name. Its verdict line reads `carried`, and it wakes no one. | `docs/decisions/no-merge-onto-red-main.md` | — |
| worktree | A linked git working tree under `.claude/worktrees/`, for one agent. The Agent tool's isolation or the EnterWorktree tool makes it. | `docs/decisions/lanes-start-in-tool-worktrees.md` | — |
| session setup | The setting up of a checkout's untracked state (packages, a venv, caches, git hooks) from the steps its repo names in `.session-setup.json`. The command is `session-setup`, `hooks/session_setup.py`. | `docs/decisions/worktree-setup-is-per-repo.md` | — |
| handoff | Notes one holder writes so the next reader can continue. Two cases: a session's notes file, outside git, at `~/.claude/handoffs/<session_id>.md`, rewritten whole at each checkpoint and read by the session itself after a compaction; and a project-ops role's note to its successor. | `docs/decisions/precompact-handoff.md`, `skills/project-ops/SKILL.md` | `handover` |
| PreCompact event | Claude Code's own moment before it summarizes a conversation. Hooks under the key `PreCompact` in `settings.json` run then. The term never names our script (see swlshiv_precompaction). | `docs/decisions/precompact-handoff.md` | — |
| swlshiv_precompaction | The owner's script for the handoff at a compaction, `hooks/swlshiv_precompaction.py`. A forwarding shim stays at the old path, `hooks/precompact_handoff.py`, for one release. It answers to these events: `PreCompact` (digest), `Stop` (nudge), `SessionStart` with source `compact`, `clear` or `fork` (reorient) and `SessionEnd` with source `clear` (pointer). `PostCompact` (the re-read flag) runs `reread_check.py`, a separate script. The name has an underscore, not a dash. | `docs/decisions/precompact-handoff.md` | — |
| ruling | The owner's answer to a question, or an arbiter's inside its own repo. | `rule:output-answer-has-a-home` | — |
| decision | Only the record: one file in `docs/decisions/` for one question. It holds the ruling, the reason, and the kind and home of the ruling. An answer is a ruling, not a decision. | `rule:git-one-record-per-question`, `docs/decisions/rulings-declare-kind.md` | `ADR` |
| debt | The filed record of a known gap, or of deferred work, that Claude is likely to hit in normal work. Each debt is one file in `docs/debts/`. | `docs/debts/README.md` | — |
| note | A finding that Claude is not likely to hit in normal work. Each note is one file in `docs/notes/`. An old note is one line in `docs/debts/notes.md`, which takes deletes only. | `rule:roles-findings-are-debts-or-notes`, `docs/notes/README.md`, `docs/debts/notes.md` | — |
| guard | A hook rule that refuses one act before the act runs. Its one ask is the agent-model cap write, which auto mode refuses. It stops Claude's mistakes, not an attacker. | `hooks/guard.py`, `docs/decisions/guard-guards-mistakes-only.md` | `gate` |
| check | A lint, a suite run or a CI job that passes or fails a change. It is the one word for any such unit; `test`, `suite` and `lint` name a kind of it. A check never asks. `lint/rule_audit.py` gives a rule that a check holds the kind `check`. | `docs/decisions/guard-guards-mistakes-only.md` | `gate`, `merge gate` |
| hang stop | The stop of a run step, lane lint step, touched test or mutation shard that prints no new byte and uses no CPU in any process under it for N seconds (600 by default, `hooks/_nowindow.py` `HANG_SECONDS_DEFAULT`), or whose lines keep arriving for N seconds with none new. No job or step has a time cap, and no mutant has one (`docs/decisions/time-limits-end-hangs-only.md`). GitHub's own 360-minute job limit and a third-party `uses:` step are outside it. It ends the process tree and prints one `HANG` line. | `docs/decisions/hang-stop.md` | `idle stop` |
| quiet stretch | A period with no new output from a step that is under the hang stop. One of more than 60 s is recorded: `bin/verdict` prints one `verdict: quiet stretch:` line with its length, CPU, new processes and bytes read. It stops nothing; the hang stop decides that. Each run under the stop also prints its longest one, of any length, as `verdict: longest quiet stretch:`. | `docs/decisions/hang-stop.md` | — |
| fix verifier | The reviewer that verifies one fix. It is a fresh reviewer's read of the diff from a reviewed head to a new head, after any review round. It confirms that a small fix fixes one named finding and adds nothing else. It is a reviewer's read, not a `check` and not a `round` of its own, though its brief may carry the `Round N of 3 (fix check)` form (see fix verifier marker). Every fix verifier runs the reviewer round row `fix verifier` (`agent-model-cap`). Its PASS ends review after any round, for every change (owner item 741, 2026-11-13 13:29 CST; owner, 18:35 CST, relayed, extends it to a failed round 1 or 2). The name is the retrospective session's pick under the owner's leave, 2026-11-10 14:33 CST. Its flag `--fix-check` stays. Its marker form `Fix check` stays. Its marker form `(fix check)` stays. | `rule:roles-review-cap-three`, `docs/decisions/hold-unsafe-after-round-3.md`, `agents/reviewer.md` | `fix check` |
| record | One file in `docs/decisions/`, `docs/debts/` or `docs/plans/`, or one rule in `CLAUDE.md`. Its slug is its id. | `rule:git-record-own-file-per-kind`, `rule:git-one-record-per-question` | `entry (this sense)` |
| feedback log | The one log of owner feedback for a repo. It replaces the per-session inbox file. | `docs/decisions/session-tiers.md`, `docs/decisions/owner-feedback-inbox.md` | `per-session inbox`, `inbox file` |
| review log | A comment on a PR that holds the review rounds, verdicts and net value for one head sha. It is a PR comment and never a file, so it is not a `record`. Its slug `pr-review-record` stays. Its function `review_record_problem` stays. Its flag `--review-record` stays. | `docs/decisions/pr-review-record.md` | `review record` |
| finding | Anything a reviewer or an audit reports. An open finding becomes a debt or a note. | `rule:roles-findings-are-debts-or-notes` | `issue (this sense)` |
| prior work | What already exists for a job (test, record, debt, note, step, skill, guard or capability). Before you make a new one, find it with one search and remold it: reshape, merge or replace it in place. Make a new one only when nothing fits. | `docs/decisions/check-before-add.md` | `extend before add` |
| defect | Wrong behaviour in code or a check. | `rule:outcomes-tests-are-statements` | `bug` |
| round | One review and the fix after it. A change gets at most three. A fix is labelled by the review it answers, `Fix for review N`. Not built: the guard still reads the marker `Round N of 3`. Today the builder brief for the fix after review N-1 carries it. The guard reads it on a line that starts with it, or as the leftmost marker in a first line that starts with none. | `rule:roles-review-cap-three`, `rule:roles-third-round-steps-up` | — |
| fix verifier marker | Either of two forms on a reviewer brief. `Fix check` at the start of its first non-blank line, blanks allowed ahead of it, case-sensitive: it lifts any round. Or `Round N of 3 (fix check)` at the start of any line: the guard reads it as the round marker (see round), so it lifts rounds 2 and 3 only. Either form lets that reviewer run the reviewer round row `fix verifier`. Not built: the code still reads these forms; the rename to fix verifier is not built. | `docs/decisions/agent-model-cap.md`, `hooks/shared_names.py` | — |
| audit marker | The first `Audit:` on the brief's first non-blank line, with any text ahead of it. Case-sensitive. The guard lets an `Agent` or `Task` Explore spawn run above its row only with it (the `Explore that audits or judges meaning` row of `agent-model-cap`). | `docs/decisions/agent-model-cap.md`, `hooks/shared_names.py` | — |
| safety hole | One kind of worse finding: a guard or check that lets through an act that main refuses or asks about. Always both words. | `rule:roles-review-cap-three`, `docs/decisions/hold-unsafe-after-round-3.md` | `hole` |
| refuse | What a guard does when it stops an act. The code wraps Claude Code's own `deny` and `block` values in `refuse()`. | `hooks/guard_core.py`, `docs/decisions/guard-guards-mistakes-only.md` | `block (this sense)`, `deny` |
| owner | The person who owns these repos. The owner makes grants and rulings. An arbiter makes grants and rulings too, each marked as the arbiter's and ranking below the owner's. An arbiter's grants and rulings hold inside its own repo. The owner can overturn either. `CLAUDE.md` speaks as the owner. | `rule:outcomes-grant-covers-named-act`, `docs/decisions/session-tiers.md` | — |
| chat | The reply, or the terminal question box, where a session talks with the owner. Its saved file is the session's transcript (`transcript_for` in `hooks/override.py` finds one by id). | `rule:questions-go-to-owner`, `docs/decisions/questions-go-to-owner.md` | — |
| mailbox | The git store that carries messages between a cloud session and sessions on the owner's computers. One file per message under `mail/<addr>/`; a take moves it to `done/`. The slug `owner-feedback-inbox` stays: it names the feedback log, not a mailbox. | `docs/decisions/session-messages.md` | `inbox (this sense)` |
| intercom | One typed message from the owner to each local session open at confirm or loaded by its due time, sent through the session-board store, not the mailbox. `/intercom` writes it. | `docs/decisions/intercom.md` | — |
| override | A prompt from the owner that starts with `override`, or puts it alone on a line. A relay also counts when its quote equals one whole record he typed in the sender's chat, and an open roadmap step carries that quote (decision `owner-override`). The guard then lets a refusal or an ask through, once or for a set time. It grants no model: a model he names is a held model. | `docs/decisions/owner-override.md` | `override pass` |
| grant | Leave to do one act, once or standing, from the owner, or from an arbiter marked as its own, for its own repo only. An arbiter's grant never includes Opus. It covers the act it names, never a variant. A merge grant is one kind. Claude Code's own approve button is the platform's word, not a grant. | `rule:outcomes-grant-covers-named-act`, `docs/decisions/session-tiers.md` | `owner word`, `approval` |
| lease | A git branch `lease/NAME` on a repo's own remote that one session holds. The holder takes it and gives it back; the owner lifts it. The triage lease is one kind. | `docs/decisions/lease.md`, `hooks/lease.py` | `role lock`, `triage lock` |
| resource-manager | PLANNED, NOT BUILT. One per machine, owning every shared resource there (sims, database branches): one place to ask, one view of load and disk. | `docs/decisions/resource-manager.md` | — |
| in service | A state the owner grants by typing `in service <name>`, where the name is one guard rule id or one hook file. The guard or hook then lets that name's refusals through, in every session (or only this session and its agents, with `in service here <name>`), until his `in service off` word. It has no timer and spends no override. | `docs/decisions/in-service.md` | — |
| step grant | A grant that triage writes on a lane's roadmap step, in the step's `grants` field. It lifts the spawn refusal of the model its words name (Opus or Fable), for that lane. | `docs/decisions/agent-model-cap.md`, `docs/decisions/owner-override.md` | — |
| held model | The model the owner names in his own typed words. It is held for the session he typed it in, or for the session that receives a relay of his words (an override too, see that row). It is held for that session's agents too. The hold ends at his end word, at a judge's change, or when a stated length ends. With no stated length, it also ends at the end of the flow: the next report or his next typed prompt. It is the ceiling for the roles he names. It lifts a spawn refusal only on its own model. It sits in the session's pass file, with a `model` field. | `docs/decisions/agent-model-cap.md` | — |
| coordinator | The one standing session that runs a repo's build. It starts triage, then the lanes, and talks with the owner. | `docs/decisions/session-tiers.md` | `oversight session`, `primary orchestrator` |
| triage | The standing session that keeps the triage lease, `lease/triage` (owner, 2026-12-05 22:28 CST, "a: one lease", relayed by the Mac lane; gloss is the Mac lane's; decision `lease`). Triage is also a hat, held per repo by one holder at a time, a session or an agent (owner, 2026-11-24 11:16 CST). A holder is the session or agent that holds the triage hat for a repo. The holder writes the roadmap and the page, as the page writer (see that row). A coordinator starts the first holder. A session takes the hat with `lease take triage`; the guard proves it by that lease held under the session's own id. | `docs/decisions/session-tiers.md` | `gatekeeper` |
| page writer | Whoever holds `lease/triage` now, a session or an agent (owner, 2026-12-05 22:28 CST, "a: one lease", relayed by the Mac lane; gloss is the Mac lane's; decision `lease`). The holder writes the page (owner, 2026-11-10 14:30-14:32 CST), and its own agents may too (owner, 2026-11-24 11:16 CST). When no triage session runs, any session, a lane included (owner, 2026-12-05 22:05 CST, typed on the waiting page, ruling own-994), takes the lease with a plain take (`lease take triage`), writes, and gives it back. In a run with one lane, the lane wears triage's hat and writes it (owner, 2026-11-10 14:33 CST). | `docs/decisions/session-tiers.md`, `docs/decisions/lease.md`, `skills/waiting-page/SKILL.md` | waiting-page writer |
| receiver | The roadmap step an open item's `home` names, which its answer feeds; where the repo has no roadmap, the `decision`, `debt` or `todo` record it names. The lane that holds that step, or its next try, takes the answer. Never a session id. Older text still uses "receiver" for the lane an item's `lane` names (busy-lane path, not yet built away). | `docs/decisions/questions-go-to-owner.md` | — |
| page | The repo's one page, that the page writer writes (see that row). It holds the waiting items and the Status tab. Its role `waiting-page` stays. `waiting_page` stays. `set_waiting_page` stays. `is_waiting_page_url` stays. `set-waiting-page` stays. `roadmap-page` stays. `waiting-page-frame` stays. `calm-waiting-page` stays. `artifacts/waiting-page-frame` stays. `artifacts/calm-waiting-page` stays. | `docs/decisions/questions-go-to-owner.md`, `skills/roadmap/SKILL.md` | `triage artifact`, `roadmap page`, `waiting page` |
| arbiter | A standing session that is a decider only, one tier below the owner in its repo. It makes rulings and grants, each marked as its own (owner, 2026-11-10 14:23 CST). It may start only read-only agents (Explore, refuter) to gather evidence. It builds nothing, starts no lanes, and grants no Opus (owner, 2026-11-10 15:08 CST, G13). Its grants and rulings reach its own repo only (retrospective session, 2026-11-10 14:44 CST). Any repo may have one, for long-running work. A coordinator starts one only on the owner's grant, such as "spawn arbiter". Batch checks are not its job. <!-- model-row-ok: an unchanged model statement, only its batch runner wording changed --> | `docs/decisions/session-tiers.md` | — |
| consultant | A session role. The owner starts it on demand in claude-settings; no coordinator starts it. It talks with the owner, runs read-only audits, keeps one plan file rewritten in place, and sends each ruling to triage. A finding about another repo goes to that repo's triage. It builds what the owner asks of it and merges pull requests under the standing merge role, any ready one and a draft only its own. Its rulings count with the owner's authority, but are marked as the consultant's, never as the owner's. It ends when its plan lands. The name advisor is not used for it, since the built-in advisor had it (owner, 2026-11-11, box answer "Add consultant role" before 10:58 CST). | `docs/decisions/session-tiers.md` | — |
| topic | The one subject a lane holds. The brief's first line names it as `Topic:`. Unrelated work starts a new lane. | `docs/decisions/session-tiers.md` | — |
| spawner | A session that starts its own agents: builder, reviewer, designer, Explore or refuter. Any session role may be one. A lane that builds a short list of edits itself, with no agents, is no spawner (owner, 2026-11-10 14:55 CST, G12). | `rule:roles-orchestrator-never-builds`, `docs/decisions/session-tiers.md` | `orchestrating session`, `spawning session`, `session that spawns agents` |
| session role | A set of jobs that a session holds, worn as a hat: coordinator, triage, lane, arbiter or consultant (triage may also be held by an agent; see the triage row). One session may wear several hats, and in a run with one lane, that lane wears every hat it needs (owner, 2026-11-10 14:33 CST). How many sessions share the hats depends only on the size of the run, never on local versus cloud. The pin test `test_the_tier_line_does_not_say_once_except_in_ready_once` stays. | `docs/decisions/session-tiers.md` | `shape (this sense)`, `solo run`, `tier` |
| standing session | A session that lives across many lanes until autocompact. Triage (the standing session that keeps `lease/triage`; see the triage row), and the arbiter compact in routine use (owner, 2026-11-10 14:29 CST). The coordinator rotates one only when it goes stale or breaks. A coordinator has no successor. | `docs/decisions/session-tiers.md` | — |
| task | What one brief asks one agent to do. | `rule:roles-brief-contents` | — |
| builder | An agent that does one briefed task in its own worktree and runs the check that proves the task done. A builder never reviews its own work. Only an agent is a builder. A script is never a builder. | `agents/builder.md` | — |
| test-author | An agent that remolds the case that covers the behaviour, or writes a new one only when none does, and shows it red on the old code, before a builder changes product code. | `agents/test-author.md` | — |
| reviewer | An agent that judges the work of a builder against its brief and the governing decisions. A reviewer never edits. | `agents/reviewer.md` | — |
| session | A top-level Claude Code conversation. | `rule:roles-pick-mode-from-request` | `bridge session` |
| session state | The record a session saves to git at turn start and at turn end: its id, repo, title, code, state, why, since and at. It sits in the session's own ref, `refs/heads/state/<session id>`, in the mailbox repo. The page reads every such ref. | `docs/decisions/session-state-ref.md` | `state file` |
| agent | Anything the Agent tool or a workflow starts. Claude Code's own names `SubagentStop`, `SubagentStart` and `subagent_type` stay as the platform spells them. | `rule:roles-one-role-per-agent` | `subagent`, `sub-agent`, `worker (this sense)`, `helper (this sense)` |
| Explore | Claude Code's built-in read-only search agent. It runs its row, or the `Explore that audits or judges meaning` row with an audit marker. | `docs/decisions/agent-model-cap.md` | — |
| Plan | Claude Code's built-in read-only planning agent. It runs its row. | `docs/decisions/agent-model-cap.md` | — |
| record-writer | An agent that writes Markdown records only. It runs its row. | `agents/record-writer.md` | — |
| fan-out | One session starts several agents at once, each in its own checkout. | `rule:parallelism-each-own-checkout` | — |
| suite | Every test a check runs. | `rule:roles-each-layer-proves-once` | — |
| test | A check that runs code and asserts on what the code did. Say test only for that kind; say check for any pass or fail unit. | `docs/decisions/lanes-run-no-full-ci-job.md` | — |
| lint | A check that reads the repo and runs none of it. | `docs/decisions/lanes-run-no-full-ci-job.md` | — |
| mutation test | A script that breaks the code on purpose, one mutant at a time, to prove the tests catch each break. | `hooks/mutate_guard.py`, `janitor/mutate_sweep.py` | `mutation harness` |
| red run | The recorded run of a test-author's case on the old code, where it fails. The case remolds the case that covers the behaviour, or is new only when none does (decision `test-practices` P12, remold before add). | `rule:roles-each-layer-proves-once` | `red proof` |
| step | One item of planned work on the roadmap. | `rule:speak-cite-id-plus-gloss` | — |
| CI step | One `- name:` entry in a CI job. Always say "CI step", never a bare "step". | `lint/rule_audit.py` | — |
| command | One command in a shell chain. One shell call holds one or more commands. | `docs/decisions/ask-commands-run-alone.md` | `command step` |
| designer | An agent that draws an HTML mockup of each changed screen before the builder starts, except on a text-only change (decision `design-agents`). It writes only in the design folder. | `agents/designer.md` | — |
| design reviewer | An agent that judges built screens against the mockup (or, for a text-only change, main's screenshots) and the repo's design rules, with a verdict per screen. It is not blind, and it never edits. | `agents/design-reviewer.md` | — |
| refuter | An agent that argues against another agent's verdict and tries to refute it. The plan refuter is one case: it reads a Plan agent's plan beside the task brief, and nothing else, and tries to refute its premises and find a simpler route. A refuter may also check one pick, when no consultant is reachable (decision `plan-refuter`). It runs the refuter's model, as decision `agent-model-cap` sets it. It never edits. | `agents/refuter.md` | — |
| mockup | One HTML page in the design folder that draws a screen at every size and theme, with a notes file beside it. | `agents/designer.md` | — |
| blind designer | A designer whose brief names only the screen's job, users, data shapes and the house UX rules. Its brief withholds the current screen and the repo's design spec, and it is told not to read them. | `skills/design-explore/SKILL.md` | `blind lane` |
| informed designer | A designer whose brief gives the current screen, its mockups, spec and tokens. | `skills/design-explore/SKILL.md` | `informed lane` |
| directed designer | An informed designer plus one named direction, such as denser or phone first. | `skills/design-explore/SKILL.md` | `directed lane` |
| fact line | An indented list line under a map line. Its prose ends with ` — ` and one backtick cite of a code symbol's value or of a `uses` relation. | `skills/plain-english-map/SKILL.md` | — |
| value cite | The cite form that says a value: one backtick span, `file: NAME = literal`. MAP9 reads it as the tail of a fact line. The stale-cites check (STALE008) reads the same span in any prose line, for a `.py` file. | `docs/decisions/stale-cites-at-merge.md` | — |
| Red-run trailer | A commit-message line on the commit that adds test lines: `Red-run: <command> -> <N> failed on <sha>`, `Red-run: none: <reason>`, or `Red-run: ci-pending: <file> [<Class or Class.test>]`, which the `checks` run proves (in a repo without that step, or for a file Linux cannot run, a later `Red-run: ci <run id> -> <N> failed on <sha>` resolves it). It records that each case failed on the old code. | `docs/decisions/red-run-trailer-on-test-commits.md` | — |
| Case trailer | A commit-message line on a commit that adds test lines: `Case: extended <path>::<case>` (the case exists in the commit's parent tree; `<case>` may also be a table a loop registers cases from) or `Case: new: none covers <behaviour>` (needs a real red run, never `Red-run: none`). `lint/check_red_run.py` fails a missing case and a new case with `none`, and prints a missing line as OBSERVE. | `docs/decisions/red-run-trailer-on-test-commits.md` | — |
| Verified line | A commit-message line on each lane commit that says how the commit was verified: `Verified: <command> -> <verdict>`, or `Verified: none: <reason>` when no command ran. `lint/check_red_run.py` reads it in observe mode, so a missing line is printed and fails nothing. `stamp` stays as the name of the tool in actions/stamp. | `docs/decisions/verified-trailer.md` | `stamp`, `gate` |
| stalled step | A step that reads `doing`, with no live lane and no open PR on its head refs. A `paused` field takes it off the list only when valid; a wrong-shaped one still stalls it (see paused step). The roadmap build prints `stalled step: <id>` and exits 1 until triage sets it `todo` or `done`, or pauses it. A waiting-page item whose lane is gone prints the same way. | `skills/roadmap/SKILL.md` | `stuck step` |
| paused step | A step triage has set aside with a `paused` field: why, who decides (owner, coordinator or triage), when. It is off the stalled and ready-not-started lists while the field is valid; a wrong-shaped pause still stalls the step. A live lane resumes it. | `skills/roadmap/SKILL.md` | — |
| paused repo item | An open feedback log `repo` item that carries `paused: owner <date> <time> <zone>, "<ruling>"` after its home. The Stop guard demands no send for it. Only an owner pause counts; any other `paused:` is ignored and the item still blocks. | `docs/decisions/owner-feedback-inbox.md` | — |
| step status | The `status` field of a roadmap step. The roadmap build knows these and no others: `todo`, `ready`, `blocked`, `folded`, `doing`, `active`, `done`; any other value is listed as unknown status. The next four rows say what each means. | `skills/roadmap/SKILL.md` | — |
| todo step | An open step not started. `ready` is the build's second spelling of the same status and reads as `todo` everywhere (`TODO_STATUS` in `build.py`). Only a todo step can be a ready-not-started step. | `skills/roadmap/SKILL.md` | — |
| blocked step | An open step that waits on something outside it, named in its `blockedBy` field or its note. The stale and empty-note rows never list it, because the wait is on purpose. | `skills/roadmap/SKILL.md` | — |
| folded step | A step whose work moved into another step, so it is not built on its own. The stale and empty-note rows never list it. | `skills/roadmap/SKILL.md` | — |
| live step | A step that reads `doing`: an open pull request has a `Step:` line for it. No step file stores it. With no live lane and no open PR on its head refs it is a stalled step. | `skills/roadmap/SKILL.md` | — |
| ready-not-started step | A `todo` or `ready` step in phase `now`, not landed, with no live lane, no open pull naming it, no valid `paused` field and no open page item homed on it that lacks a lane. The roadmap build prints `ready not started: <id> (<age>h)`, and `ready over limit: <id> (start lane; owner <owner>; age <N>h)` with exit 1 once its age is more than 24 hours old. | `skills/roadmap/SKILL.md` | — |
| Unvetted | A question that reaches the owner with no past-ruling check, because the check could not run. Its text carries the line `Unvetted: <reason>`, so he reads it as unchecked. | `docs/decisions/question-form.md` | — |
| route row | One row of `hooks/route_rows.json`. It holds what a route does for one act on one surface, with its measure and its evidence. Prose cites a row as `(route <id>)` and never restates it. | `docs/decisions/claims-carry-backing.md` | — |
| fixed limit | A number an outsider imposes on our runs, or one the owner picked. It is listed in one home, `hooks/limits.json`, and read through `hooks/limits.py`. Moving each reader to the home is a later step, and copies of the number stay until then. | `docs/decisions/outsider-fixed-numbers.md` | — |
| brake mode | The owner's switch on how much CPU load the machine-load brake allows: `light` (a third less than normal), `normal` or `turbo` (a quarter more). He types `brake <mode> [8h\|30m]` or `/brake load <mode> [8h\|30m]` himself; it moves the CPU Busy and Full limits, never memory or disk, and each mode also sets how hard a build runs on a Mac. It lives in the file `state/brake-mode.json` and ends at its `until`, at `brake normal` or at `/brake load normal`. | `docs/decisions/machine-load-brake.md` | `load mode`, `power mode` |

## Retired names

A name in the first column may not appear in any tracked file or path. `lint/check_retired_names.py` reads the names from this table only. A name is a whole word in a file; a name written `(inside words)` is a hit inside a longer word too, and in any path. The third column names the files that may keep an old name, on a line marked `glossary-ok`. The check holds two short exception lists in code, which name no word to find: `PLATFORM` (Claude Code's own names, such as the hook events) and `STAYS` (one old spelling that one file keeps, in a file type a marker cannot reach).

| Old name | New name | Old name may stay in |
|---|---|---|
| `outcomes-word-covers-named-act` | `outcomes-grant-covers-named-act` | — |
| `git-one-entry-per-question` | `git-one-record-per-question` | — |
| `verification-never-dry-run-blocklist` | `verification-never-dry-run-refusal-list` | — |
| `roles-holes-are-debts` | `roles-findings-are-debts-or-notes` | — |
| `owner-override-pass` | `owner-override` | — |
| `cite-by-id-blocks-unread-file` | `cite-by-id-refuses-unread-file` | — |
| `reply-judge-samples-never-blocks` | `reply-judge-never-refuses` | — |
| `git-env-set-denied` | `git-env-set-refused` | — |
| `settled-question-check-gap` | `settled-question-unchecked` | — |
| `override_pass` | `override` | — |
| `set_pass_context` | `set_override_context` | — |
| `set_pass_veto` | `set_override_veto` | — |
| `_pass_who` | `_override_who` | — |
| `never_passed` | `never_lifted` | — |
| `OPUS_PASSED` | `OPUS_LIFTED` | — |
| `"opus-pass"` | `"opus-override"` | — |
| `Override pass:` | `Override:` | — |
| `override pass` | `override` | — |
| `owner's word` | `owner's grant` | — |
| `recovery-must-not-gate-on-its-own-state` | `recovery-independent-of-state` | — |
| `gates-job-near-timeout` | `checks-job-near-timeout` | — |
| `verification-recovery-not-gated-on-own-state` | `verification-recovery-independent-of-state` | — |
| `roles-third-try-steps-up` | `roles-third-round-steps-up` | — |
| `merge_gate` | `merge_check` | — |
| `outcomes-tests-are-claims` | `outcomes-tests-are-statements` | — |
| `ux-claims-are-true` | `ux-statements-are-true` | — |
| `measured-claims-no-home` | `measured-statements-no-home` | — |
| `roles-sonnet-is-the-default` | `roles-model-per-role-table` | — |
| `running_lane_hit` | `running_agent_hit` | — |
| `RUNNING_LANE_TOOLS` | `RUNNING_AGENT_TOOLS` | — |
| `LANE_TOOLS` | `START_TOOLS` | — |
| `Lane kind:` | `Designer kind:` | `hooks/test_blind_brief.py` |
| `mutation harness` (inside words) | `mutation test` | — |
| `AUTHOR_HARNESS` (inside words) | `AUTHOR_MUTATION_TESTS` | — |
| `ask-steps-run-alone` (inside words) | `ask-commands-run-alone` | — |
| `roles-one-role-per-worker` (inside words) | `roles-one-role-per-agent` | — |
| `output-never-echo-worker-report` (inside words) | `output-never-echo-agent-report` | — |
| `worker_transcript` (inside words) | `agent_transcript` | — |
| `WORKER_FOLDED_KEYS` (inside words) | `AGENT_FOLDED_KEYS` | — |
| `ask_step` | `ask_command` | — |
| `ask_steps` | `ask_commands` | — |
| `count_step` | `count_command` | — |
| `count_steps` | `count_commands` | — |
| `harmless_step` | `harmless_command` | — |
| `harmless_steps` | `harmless_commands` | — |
| `background_step` | `background_command` | — |
| `background_steps` | `background_commands` | — |
| `ask step` | `ask command` | — |
| `ask steps` | `ask commands` | — |
| `harmless step` | `harmless command` | — |
| `harmless steps` | `harmless commands` | — |
| `chained step` | `chained command` | — |
| `chained steps` | `chained commands` | — |
| `subagent` (inside words) | `agent` | — |
| `sub-agent` (inside words) | `agent` | — |
| `harness scope` (inside words) | `ci scope` | — |
| `harness-scope` (inside words) | `ci-scope` | — |
| `HARNESS_SCOPE` (inside words) | `CI_SCOPE` | — |
| `red proof` (inside words) | `red run` | — |
| `red-proof` (inside words) | `red run` | — |
| `building-guard-needs-incident` | `building-guard-needs-mistake-or-grant` | — |
