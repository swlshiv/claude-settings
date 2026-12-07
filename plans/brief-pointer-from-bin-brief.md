## Coordinator's picks after this plan (00:10 CST Dec 7)

Not owner words. The Coordinator picked these; they can be undone. Refuter a205130aa58a85314 checked them. Where they differ from the plan below, they hold.

1. Explore agents fall under the pointer rule. `bin/brief --role explore` already has a template. Its `--task` form must work with no roadmap step, and the resolver must keep the `Audit:` first line.
2. Refuter: the printer joins the parts word for word and refuses any extra input. Two forms: task plus plan, and question plus options plus lean (decision plan-refuter, a pick gets a refuter).
3. Pre-push checks: the brief names every check the change hits. The builder runs only the hit rows that need no PR body (for example the No-window spawn check). The lane keeps the full Pick 3 list. The plan's change to agent-full-lint is dropped.

Start timing: no build until the owner says so. The first build act then is a probe of whether a worktree agent can read `~/.claude/briefs`.

TASK BRIEF (word for word, as given to the Plan agent)

Owner words (Shivam, 22:44 to 22:51 CST Dec 6, typed in the coordinator's chat): "what's the point of having templatized briefs if ure gonna waste everyone's time and money using hand written ones ... it's frankly problematic even if it gets blocked and then u correct it, bc it means u wasted tokens first hand writing it, so it needs to be mechanized/guided from an even earlier level -- how can we do that?" and "this applies to the mechanization/utilization of every type of subagents' templatized briefs". Also: "why isn't the brief of every builder more dynamic given the tests run first and the problem is already known + what ci/merge stuff it'll hit along the way?" and the guard should refuse a builder brief that "wasn't printed by bin/brief". Owner then: "look into C, but probably I lean A but I'd need info on C".

Options put to the owner: (a) pointer briefs: `bin/brief` writes the brief to a registered file for every role, the spawn prompt is one line "Brief: <path>", the guard refuses any other prompt; (b) a reminder hook before each Agent call; (c) a PreToolUse hook rewrites the prompt into the template.

Questions asked of the planner: 1 why `bin/brief` takes a roadmap step and what a PR/branch form would need; 2 whether it is a gap in `cheap-lints` that a run can print only "start:" lines and no per-check verdict; 3 whether a PreToolUse hook can change the Agent tool's prompt (option C); 4 design of option A (registry, proof the file came from bin/brief, roles with no template, follow-up fixes, how the brief learns the checks the change hits); 5 which guards and records it touches and the red-first test for each.

Repo: /Users/shivinate/Developer/claude-settings. Rules: owner rulings are arguments, not law; one home per capability; no time estimates without a measure; plan steps small enough for one builder each with the check that proves each done.

Evidence the brief gave: three PRs went red on checks only CI's lane-touched-tests catches (#4485 lint/test_no_window_spawn.py marker placement; #4490 lint/test_rule_audit.py rule cite; #4478 lint/test_guard_inputs.py, hooks/test_mutate_mutants.py, lint/test_ci_scope.py). `.github/stamp.json` merge.readyDiffChecks lists four checks; agents/builder.md says run `cheap-lints --diff <base>`. `mutate_guard.py --tests-for hooks/guard_merge.py` names lint/test_rule_audit.py; `--tests-for merge/launch.py` names nothing for test_no_window_spawn; none names the list-file tests.

PLAN AGENT REPORT (word for word)

**Recommendation: Option A, pointer briefs.** But two cheaper steps come first, and they would have caught today's reds. Each red check except `test_mutate_mutants` is already named in a written list in decision `lanes-run-no-full-ci-job` (Pick 3, the lane's pre-slot CI steps, line 76). Nothing runs that list. Option C (rewrite) misses the owner's outcome even if it works: the coordinator still writes the prose first.

**Premises**
- P1, from the brief: hand-typed builder briefs pass the guard. **Holds.** `spawn_brief_hits` (hooks/guard.py:2054) checks content only. No rule checks where a brief came from.
- P2, from the brief: the three reds are ones "only lane-touched-tests catches". **Fails for #4485** (merge launch imports), measured. `suites_for_paths(union=True)` on `merge/launch.py` and `merge/test_launch.py` names no no-window suite. `test_no_window_spawn` is a whole-repo audit in checks.yml:513-515, and checks.yml skips every job on a draft (line 113). **Holds in part for #4478** (prior-work blind tag): the red head 90c14cec9a selects test_guard_inputs, test_ci_scope and test_rule_audit, but not test_mutate_mutants. Which CI run went red for each PR is **unknown**: the brief names no run read.
- P3, from the brief: readyDiffChecks has 4 rows. **Holds**, stamp.json:31-36.
- P4, from the brief: `--tests-for` misses the list-file tests. **Holds.** It uses `union=False` (mutate_guard.py:5463-5470), so a file in REPORT_TARGETS gets only its listed suites. CI's selector uses `union=True` plus `scope_readers` for added files.
- P5, owner's words 22:44-22:51: refuse a builder brief that bin/brief did not print. **Holds as his word**, but a guard landed today would cry wolf. No printer form exists for a PR or fix with no step (Q1).

**1. Why bin/brief takes a step**
- The step slug is the key for the rulings: `governing()` in brief_from_step.py matches the ruled store's step field and note ids. The step also gives title, why, source, `done_check` and `ci_only` (`step_values`).
- The source is decision `lane-brief-from-step` (owner, 13:37 CST Nov 13).
- No PR or branch form exists. `main()` needs a positional slug, and a slug with no step file exits 1 (`read_step`).
- The nearest thing is `bin/lane-start`, which already takes a `<brief-file>` argument (bin/lane-start:2).
- PR 4329 ("Brief pointer resolver") only shares the name: it resolves rule anchors in `anchor_sentences`, not brief files.
- A PR form would need:
  - the step from the head branch slug, else from the PR body, else "Rulings: unknown (no step)";
  - Files from `git diff --name-only origin/<base>...<head>`;
  - Done-check from `mutate_guard.py --lint-suites origin/<base>` plus the pre-slot rows the diff hits;
  - the "PR and head" line filled in;
  - `--task` and `--finding` flags to fill the `<coordinator ...>` markers, refusing to print while any marker is left.

**2. cheap-lints: yes, a gap**
- The verdict rows (`pass|fail|unknown NAME`) print only after every job finishes (`say` in `pre_ready_rows`, merge.py:6388). Then comes the summary line (bin/cheap-lints, last lines).
- While it runs, only ci-job's `start: <step>` lines appear, on stderr (bin/ci-job:1242).
- A killed run prints no row, no unknown and no summary. A reader of the exit code is safe. A reader of the text sees no `fail` and can take that as a pass.
- builder.md:65 says "report an unknown as unknown", but that can never fire for a killed run.
- lint/test_cheap_lints.py has no case for an unfinished run.
- The 4-row run took 85.3 s (n=1, decision `lanes-run-no-full-ci-job`). The default Bash limit is 120 s.

**3. Option C (hook rewrites the prompt): unmeasured**
- `updatedInput` works today for Bash (hooks/stall_watch.py:816).
- The installed 2.1.337 binary has a general per-tool path: schema check, reserved-key refusal, and "hook changed this call's input after auto mode reviewed it".
- Nothing in the binary shows the Agent tool specifically. It also has a string saying a session whose server checks calls before a hook changes them denies the changed call, which is a risk for cloud sessions.
- I ran no probe. It needs a plugin folder, and I cannot write files. The recipe is plan step 0.

**4. Option A design**
- **Where the files live:** `~/.claude/briefs/<sha256(body)[:16]>.md`, outside every repo. The janitor removes old ones; the age is not picked yet.
- **Proof it came from bin/brief:** the file name is the hash of the body. The guard recomputes it, and refuses Write, Edit and Bash writes into that folder. No HMAC (decision `guard-guards-mistakes-only`).
- **Cost:** one file write per bin/brief run, and one read plus one hash per spawn, inside the guard process that already runs. No log, no timer.
- **The spawn prompt:** one line, `Brief: <path>`.
- **The "writes no file" contract** (bin/brief:4, brief_from_step docstring) gets rewritten in place. No test pins it; grep found none.
- **Roles with no template today:**
  - record-writer, informed designer, directed designer and design-reviewer: add rows to `ROLE_AGENT`.
  - Blind designer: stays on skills/design-explore/blind-brief.md and `blind_brief.py`. It gets the pointer form only, not a second home.
- **Follow-up fixes on an in-flight PR:** the `--pr N` form from Q1.
- **How the brief learns the checks it will hit:**
  - `suites_for` calls `suites_for_paths(union=True)`, plus `scope_readers` for a planned new file (`--new PATH`).
  - It also prints the pre-slot rows that the files' paths trigger.
  - Whole-repo audits such as No-window spawn check are not found by import scan. They come only from the declared pre-slot rows.
- **SubagentStart cannot inject the brief:** its payload, as the docs give it, has no prompt field (hooks/test_agent_brief.py:175).

**5. What this touches, and the red-first test for each**
- `spawn_brief_hits`, `step_up_hit` (guard.py:2069), agent-role-model (guard.py:3979) and the prior-work reader (`PRIOR_WORK_EXEMPT_ROLES`, guard_core.py:2536) all read markers from the prompt text. Each must read the pointed file through one resolver. Otherwise round and model markers go unseen, which is a safety hole. Tests: hooks/test_guard.py families and tests/guard/s40805-role-model.py.
- `blind_brief.py`: hooks/test_blind_brief.py.
- `answered_claims.py` (decision `answered-claims-match-page`): hooks/test_answered_claims.py.
- `call_judge.py` (rules roles-brief-contents and tokens-point-brief-at-files): hooks/test_call_judge.py. A printed brief could skip its Haiku call.
- `lane-start`: lint/test_lane_start.py.
- The printer: skills/project-ops/tests/test_brief_from_step.py.
- Pre-slot rows: guard_stream `agent_full_lint_hit` and its tests.
- A new guard module also needs `.github/guard-inputs.txt`, ci-scope.sh and `GUARD_MODULE_FAMILIES` rows. That is the #4478 trap.

**Plan** (every test step: red-run on a named old commit, test-practices P2; refusal cases name their rule, P3; remold before add, P12)
0. Probe C. Haiku `claude -p --plugin-dir <scratch>` whose PreToolUse hook on Agent returns `updatedInput.prompt="Reply exactly REWRITTEN"`. Pass if the subagent's reply is REWRITTEN. Same run: does a worktree agent's Read of `~/.claude/briefs/x` prompt for permission?
1. cheap-lints: print each job's rows when that job ends (no-`pre` path only), and end every run with the summary line. Builder.md: no summary line means unknown. Check: a 2-job fixture case in test_cheap_lints.py whose second job is killed shows job 1's rows and no `pass` summary.
2. Move the Pick 3 list into a stamp.json key, `merge.preSlotChecks` (step, job, path triggers). Add `cheap-lints --diff <base> --pre-slot` to run the rows the diff hits, and let agent-full-lint allow that form. Check: a fixture where a diff touching `merge/` runs No-window spawn check. Departs from: Pick 3 says `merge --lane-lint` replaces the list once debt `windows-lane-lint-cannot-pass` closes, and it gives the list to the lane, not to agents.
3. Printer: `suites_for` uses union plus `scope_readers`, and prints the triggered pre-slot rows. Check: `--files hooks/guard-set.txt` names lint/test_guard_inputs.py, and `--files merge/launch.py` names No-window spawn check.
4. Printer: `--pr N`, `--task` and `--finding`, and exit 3 on any `<coordinator ...>` marker left. Departs from: decision `lane-brief-from-step` ("built from its step").
5. Printer: `--out` writes the hashed file and prints `Brief: <path>` plus the json fields. Rewrite the docstrings and the decision in place.
6. Printer roles: record-writer, informed and directed designer, design-reviewer.
7. One resolver for the pointer, used by every prompt reader in Q5. Each check is shown red on a pointed brief whose markers it misses today.
8. Last: guard rule `brief-from-printer`. It refuses any spawn prompt that is not a valid pointer for builder, test-author, reviewer (fix verifier included), plan, record-writer, designer and design-reviewer, and lane briefs given to lane-start. The owner override lifts it. Three review rounds at most; the net-value test applies only if it reaches round 3 (decision `hold-unsafe-after-round-3`).

**Input Needed** (not blocking; steps 1-6 do not depend on these)
- Explore spawns: exempt from the pointer rule, or a light `--role explore --task` form? Recommend exempt: Explore spawns are frequent ad-hoc searches.
- Refuter: exempt, or `--role refuter --task-file --plan-file` joining the two word for word? Recommend the join.
- Should the pre-slot rows run per agent (owner's "dynamic" ask) or per lane (Pick 3)?

**Risks**
- A guard landed before steps 4-7 cries wolf.
- A missed prompt reader in step 7 loses the round and model checks.
- Read permission outside a worktree, and the briefs path in cloud sessions, are unknown.
- Pre-slot rows may push agent runs past 120 s.

**Unmeasured**
- Agent `updatedInput`.
- Which CI run went red for each PR.
- The time of each pre-slot row.
- Read of the briefs folder from a worktree.
- Haiku calls saved in step 7.
- The janitor age for brief files.
- Whether the SubagentStart payload carries the prompt when it actually fires (only its documented shape was read).
