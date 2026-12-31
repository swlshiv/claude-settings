# Target scope: every agent brief is built from its step and checked against the step's rulings

## Scope

The brief of each agent role and the lane brief is built from its step and checked against the step's rulings. `brief_from_step.py` prints the lane brief by default, and each agent role's brief with `--role`: builder, test-author, reviewer, fix-verifier, Plan, Explore, designer (non-blind), design-reviewer and record-writer. It prints the refuter's brief from two files, not a step (decision `plan-refuter`). Source: plan `agent-brief-templates-plan` (ledger branch), point 2 and lane L8; open-work item A2.10.

- Blind designer briefs are excluded. They follow `skills/design-explore/blind-brief.md` and name no path, spec or keep rule (decision `blind-briefs-use-a-template`).
- The field list is `BRIEF_FIELDS` in `hooks/shared_names.py`, the one home. This record copies no field.
- The start line that tells an agent to fetch its parts is built: `STEP_BRIEF_LINE` in `hooks/agent_brief.py`, through `step_brief_line`. It gives each agent type the printer serves one line, in a repo whose record branch has a ref: if the task has a `Step:` line and no `## Rulings` part, print the step's brief with `bin/brief`. The hook does not read the task, so that condition is the line's own text. For the blind roles (`BLIND_ROLES`: designer, reviewer, design-reviewer), the line adds that a blind agent does not run it. The refuter has no row in the printer, so it gets no line.

## The ruling

Owner, 2026-11-13 13:37 CST (step brief-from-step, the roadmap step that builds the brief tool). The step's source field reads "owner 13:37 CST Nov 13, via retrospective and coordinator 13:39 CST". Quote, from field why: "we need briefs to be improved then, greatly, that cna be a huge lift"

- Unverified: "yes briefs need to be templatized and token efficient and good" reached the lane only by relay (coordinator, 13:44 CST). It came from the retrospective's report, not typed to the lane.
- Owner, 13:53 CST Nov 13 (relayed by the retrospective), on ruling own-747-role-layout (the role-layout ruling, typed 13:51 CST). The layout sets session rows only (coordinator, arbiter, consultant, triage, lane kinds). Agents keep their `agent-model-cap` rows (the model-per-role table) unchanged. Its words are in the ruling entry.
- Owner, 14:05 CST Nov 13, relayed by the retrospective: the rule on the round, audit and fix verifier markers. Ruling own-r3-reviewer-sonnet-high (the round-3 reviewer ruling) holds the quote, verbatim, in three parts. Part one: "i shuld never be prompted we shd change this -- no opus round 3 here just sonnnet high". Part two: "case 2: that should be part of our brief fixes". Part three, 14:07 CST: "i mean, it shouldn't even try, the prose shouldn't say it can have round 3 opus and get it confused.."
- Owner, 14:30 CST (relayed by the coordinator at 14:46 CST; unverified): a check that only batch CI can prove is written "proved at batch CI", and the lane is not failed on it. The template carries no ruling id or measured figure. (paraphrase, no owner quote)

Part 1, the brief tool `brief_from_step` (on main, `skills/project-ops/scripts/brief_from_step.py`), builds the lane brief from a roadmap step. It fills `skills/project-ops/templates/brief.md`, which follows rule roles-brief-contents (the rule for what a brief carries). The template also carries lines that no role file or guard carries, among them: a fix round is a fresh isolated spawn; never rebase onto main after review; only triage publishes the page. `--role builder|test-author|reviewer|fix-verifier|plan|explore|designer|design-reviewer|record-writer` prints that agent's brief from the same template: the `## ` headings are `BRIEF_FIELDS` (an explore brief keeps Task, Files, Rulings and Report cap, and its Task says it writes no file, with a pointer to `agents/explore.md`), the first line is the role's marker, `--files` names the suites `mutate_guard.py --tests-for` gives, and `--json` adds the agent type, model and effort from the round rows. A template line that starts `[lane] `, `[agent] ` or `[plan] ` prints only in that kind of brief, so the role Report cap and the plan's premise form have the template as their one home. A fix verifier's brief has a finding line after `Fix check`. A role brief drops a `Grant:` line of the step's Why, which is the lane's own. Each role brief except the refuter's is judged by `spawn_brief_hits` in `hooks/guard_brief.py` before it prints (exit 3 with the rule on refusal). `judge` runs those checks too, and also `brief-dead-name`, which the printer does not. An agent brief needs no `Prior work:` line (decision `spawn-searches-existing-builds`), and `--prior-work` fills one when given. The refuter's brief is not judged; the guard passes its printed form. `bin/brief` runs the printer.
- Not in this step: a reader for owner additions to a brief (words the owner typed after the step was written). It belongs to step feedback-inbox-as-session-contex (Windows' lane), which reads the session's inbox. This printer reads only the step file and the ruled store.

- Rulings come from the step whose slug matches, open or closed, plus the ids or aliases that the step's note names. Each ruling is quoted verbatim, with its time and source. A ruling with no quote prints "(paraphrase, no owner quote)". The id and alias match is case-insensitive and whole-token at head 075aa670d2; 199 step files write ids in capitals (count unverified here).
- The step has no files or topic field. It may carry an optional `done_check` text and an optional `ci_only` flag. A missing field prints a marker that the coordinator fills in. The tool invents nothing.
- With `ci_only`, the Done-check line ends "(proved at batch CI)", and a template line says the lane does not fail on that check.
- Size, at head 075aa670d2. Words, and characters with chars/4 as an estimate:
  - Template: 821 words before the rewrite (pre-rewrite head of PR 3237, commit efc87b0c0; 5121 characters, estimate 1280). At that head: 439 words (2703 characters, estimate 676).
  - Probe: `git show efc87b0c0:` on the project-ops brief template, then `wc -w` -> 821. The current template, `wc -w` -> 439.
  - Tool output for five steps: brief-matches-rulings (brief matching) 497 words, 3061 characters (estimate 765); brief-from-step (the brief tool itself) 572 words, 3470 characters (estimate 868). Also lane-brief-template-gaps (template gaps) 477 words, 3004 characters (estimate 751). Also close-replaced-at-open (close at open) 558 words, 3442 characters (estimate 861); past-ruling-on-send (the page-question judge) 471 words, 2895 characters (estimate 724).
  - Probe: the tool run on each slug against the main checkout, then `wc -w` and `wc -c` on each output.
  - Carried from the earlier measure, not re-measured at head 075aa670d2: the same rulings ran 821-915 words before the rewrite, and hand-written lane briefs run 198-484 words.

**A task with no step.** Owner, 17:06 CST Dec 30, 2026, typed in the lane that holds step brief-pointer-from-bin-brief (every brief comes from the tool): "if you can ensure this is also done for when sessions/agents/anything writes briefs for new sessions [...] they're forced to use what's mechanically buitl rather than half assing it ( this may already be done) thatd be welcome. and if this can all be under one shared helper umbrella even better !"

- `--task "<words>"` prints a brief with no step, for each agent role the printer serves. The spawner types the task, and the flags `--files`, `--done`, `--push`, `--fences`, `--finding`, `--pr`, `--head`, `--old-sha` and `--checkout` for what only the spawner knows. `--screens`, `--mockup` and `--blind` fill a design reviewer's slots.
- Such a brief holds no `<coordinator ...>` marker. A part that the role needs and nobody gave is left out, and one stderr line names it: `brief: not given: <parts>`. The exit is still 0.
- With no step, the Rulings part says that no step was named.
- How a start is made to use the printer is the ruling below.

**Fill it in, refuse only a dead name.** Owner, 19:10 CST Dec 30, 2026, page card 1474, option d. It reads: "The session writes only the step, the task, the limits and the check, the machinery adds your rulings and the rest at the start, and only a step or ruling that does not exist is refused." It replaces his ruling of 00:07 CST Dec 7, 2026, under which a brief that the printer did not make was refused.

The lines below are the build design's reading of it, not his words:

- A start is never refused because a brief was typed by hand, is short, or names no step. The fill refuses nothing: `hooks/guard_inject.py` has no `refuse(` call. A dead step name is refused by rule `brief-dead-name`, as `fill_of_a_dead_step_name_is_refused_with_the_closest_slug` in `hooks/test_guard_inject.py` pins. A missing part is noted in a brief with a `Step:` or `PR:` line, `Step: none` too: `start_fill` in `skills/project-ops/scripts/brief_from_step.py` adds `NO_STEP_NOTE` when no step or PR is named. That note does not hold for a `Step:`-only brief whose step cannot be read: it gets no note and no unknown line, only a stderr line (debt `fill-silent-when-step-unread`, in PR #6158). A brief with neither line gets nothing added: `fill_brief` in `hooks/guard_inject.py` returns when `step_and_pr` finds neither. `fill_starts_no_process_for_a_brief_with_no_step_or_pr` in `hooks/test_guard_inject.py` pins that it starts no process, and `fill_needs_a_step_line_of_its_own` pins that no step is added from text that is not a `Step:` line.
- Two exceptions to the line above. A cloud start is refused in the two lane-start cases below. A cloud lane start with a brief line gets its lane lines added (below), with or without a `Step:` or `PR:` line.
- Where a start cannot be changed, such as an agent inside a workflow, the new agent is told to fetch the parts.
- The refusals that are live on a brief stay, such as the one on destructive git.
- Built for Agent, Task, create_session and lane starts: `fill_brief` in `hooks/guard_inject.py`, cases `fill_*` in `hooks/test_guard_inject.py`. A typed brief with a `Step:` or `PR:` line gets the parts it lacks. The fill runs after the rules judge the call, so a call that an override lets through gets no fill. A fill that a brief check would refuse gives way to a note that names the `bin/brief` command, and one that would change a marker is dropped. A cloud session gets no role lines. `Grant:` lines are left out. A `PR:` line names no tests.
- Cost: it runs only on a start, and starts no new process without a `Step:` or `PR:` line (`hooks/test_guard_inject.py::fill_starts_no_process_for_a_brief_with_no_step_or_pr`). Builder's measure, unpinned, Dec 30, 2026, one run each on a loaded Mac: a `Step:` line took 4 git processes and 1.6 to 4.6 s; a `PR:` line took 6 processes and 0.87 s, with a fake `gh`.
- Rule `brief-dead-name` (`brief_dead_name_check` in `hooks/guard_brief.py`) is the one refusal of that ruling. It judges a whole `Step:` or `Ruling:` line of an Agent, Task or create_session brief, after a fetch of the record branch and main. A doubt passes, as does a brief that may name another repo, and a shared decision, rule, ruling or step of the pointer checkout passes. Its limits are in the rule's `Rule index:` entry in `hooks/guard_brief.py`. It does not read a Workflow `agent()` prompt. Cost: it starts no process on a brief with no such line (`hooks/test_guard_inject.py::fill_starts_no_process_for_a_brief_with_no_step_or_pr`); else it reads git, and fetches for a name its step or ruling store lacks.
- Built for a desktop session's first message: `fill_text` in `hooks/start_check.py`, cases `FirstPromptFill` in `hooks/test_start_check.py`. It adds the parts as context, cut to the hook cap, with no refusal. A session whose start recorded no model gets none. Cost: once a session, on its first delivered prompt, a `Step:` or `PR:` line starts git reads, and a `PR:` line also starts `gh`.
- Built for a desktop session start: the session-board mod refuses a `start_session` or `start_lane` call whose prompt names a dead step or ruling (`desktop_start_check` in `hooks/guard_lane_start.py`, cases "start checks" in `mods/session-board/session-board.test.mjs`). `brief_dead_name_check` judges it against the start's `cwd`, or the caller's folder when the start names no `cwd` and no `repository`. A start with a `repository` and no `cwd` is not judged. Design: `plans/brief-fill-2026-12-30.md` on the record branch.

**Lane starts: two refusals.** Relayed by mail 4fd8542dedc4, from the lanes-merge-own session. That session wrote to the owner: "keep card 1474 option d, but refuse two things on a lane start: (1) no `Lane brief:` line, (2) a sentence that hands the lane's merge to another session. The cost is that a start missing either one gets refused and retyped."

owner, 2026-12-30 23:01 CST: a lane start is refused when it has no `Lane brief:` line, or when a sentence in it hands the lane's merge to another session. He typed, quoting that cost: "which is correct/fine."

This narrows option d for those two cases only. Every other start keeps option d's rule.

Built in `hooks/guard_lane_start.py` for `create_session`, and for a desktop start (`desktop_lane_hits`, run by the session-board mod). The lines below are the build's reading of it, not his words. The first three bullets are the `create_session` reading:

- `lane-start-no-brief-line` refuses a start whose first non-blank line after any `Grant:` lines is no `Lane brief:` line. Two starts are no lane and pass: a standing role's, which opens with its template's role line (`STANDING_ROLE_BRIEF_LINES` in `hooks/shared_names.py`), and one that opens `Not a lane:` and holds the line `Push to: none`. A `Lane brief:` line lower down stays under `lane-one-topic`.
- `lane-start-merge-away` refuses a sentence that gives the lane's merge to another session, matched by its shape (`_MERGE_AWAY`). Fences, quotes and blockquotes are not read. A sentence that says the merge tool refuses its confirm is not read either. A wording outside those shapes passes.
- A lane start with a brief line gets the branch switch, lease, mail and merges-its-own-PR lines it lacks (`fill_lane_lines` in `hooks/guard_inject.py`). The added merge line says it overrides a sentence above that hands the merge away.
- A desktop start is a lane only when its first line after any `Grant:` lines calls itself one (`NAMED_LANE` in `hooks/shared_names.py`). Only that start needs a `Lane brief:` line, on any line outside a fence. `lane-start-merge-away` judges that start and a start with such a line. A standing role's start and a `Not a lane:` start with `Push to: none` pass. Each rule keeps its own override. The mod passes the check the head of a long prompt (`START_PROMPT_MAX` in `mods/session-board/hooks/register.mjs`); the rest is not judged.

Part 2, the brief check `brief_rulings`, is not on main. PR 3262 built it and was closed unmerged.

- The check reads a finished agent brief beside the governing rulings of its step, and flags a drop or a narrowing of a ruling. It makes one model call per brief. Its verdicts are ok, flag, unvetted and skipped.
- A store that is absent or unreadable, a model error, or a reason that cites a ruling the check did not show gives unvetted, never ok.
- The command exits 0 for ok and skipped, 1 for flag, 2 for unvetted.
- It matches rulings by step slug only. Id and alias matching is in part 1.
- Probe counts below are PR 3262's round-1 reviewer's (the first review round), unverified on main:
  - A brief that dropped the Nov 9 close-after-replacer ruling: flagged 3/3.
  - A clean brief: ok 3/3.
  - A brief that omitted the scope add: flagged 3/3.
  - A brief with a markdown-led header: flagged 2/2 after the fix.

Covered by earlier steps. Their homes stay as they are.

- past-ruling-on-send: the page-question judge. The check (Part 2) reuses its reader and helpers.
- brief-reads-owner-rulings: checks agent spawn briefs against the rulings of the decisions a brief names. Its lane-brief entry in the call judge belongs to that step. This step adds no entry there.
- lane-brief-cites-grant: the Grant line goes first.
- lane-brief-template-gaps: four gaps. Two are kept as lines. The rest are carried by role files and guard remedies.

Cost:

- Part 1: git reads of the step and the store. No model call, no file written, no process kept.
- Part 2: one model call per judged brief, plus git reads of the store (one list, one batch read). No file, no timer (Part 2, not on main).

Known limits:

- Part 1 matches by step slug, id and alias. Part 2 matches by step slug only. A ruling filed under another step (example: pr-close-by-batch-runner) is missed.
- A mistyped step slug reads "skipped" and exits 0 (Part 2).
- A step with no topic field prints a topic placeholder that the coordinator fills.
- The spawn guard (the guard that checks agent spawns) reads a marker on any line of a brief, outside fenced text, not only the first. So the block's own listing can lift a spawn refusal.
- The spawn judge (`hooks/call_judge.py`) no longer applies a brief-contents check to any brief (owner, 23:58 CST Dec 12, 2026: about 2 catches in 3,104 builder, reviewer and test-author spawns; decision `haiku-prompt-hooks`). It reads only an Explore spawn on haiku or no model, for its model check (decision `agent-model-cap`), and a brief that names the page, for the page-item rule (decision `haiku-prompt-hooks`).
- Builder commits for part 1 and for PR 3262 edited the CI workflow wiring (test config).

Incidents:

- None. The ruling above is the trigger.

Kind: process
Home: rule:roles-brief-contents
