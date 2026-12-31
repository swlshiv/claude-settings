# brief-fill: design reports (2026-12-30)

Card 1474 option d (owner, 19:10 CST Dec 30): fill the brief in, refuse only a dead step or ruling.
Agent reports, not owner words.

## Report: planner (ac9c67e87c0acc62d)

**There is a better blend than a, b or c: the spawner writes a short brief that names its step, and the machinery fills in the rest at the start.** Refuse only a brief that names a step or ruling that does not exist. The Dec 7 plan could not pick this route, because nobody had measured whether a hook can rewrite an agent's prompt. It can, and the guard does so on main today.

I read `origin/main` at 5aa103e07. Nothing was changed.

## Premises

- P1 [code] A hook cannot change an agent's prompt, so a pointer file is needed. **Fails.** `inject` (hooks/guard_inject.py:276) already adds the prior-work block to Agent prompts. My own brief arrived with that block. This removes the need for the hash-named brief files in the Dec 7 plan.
- P2 [card] In a workflow, a refusal cannot read the brief. **Holds in part.** The guard reads a prompt typed straight into the script. It cannot read one held in a variable (`spawn_inputs`, hooks/guard_agent_spawn.py:591).
- P3 [measured] Workflow agents are out of reach of every hook. **Fails.** The agent-start hook (hooks/agent_brief.py) reached 33 of 33 workflow agents and 37 of 37 others in this machine's transcripts. It can add text, but whether it can see the prompt is unknown.
- P4 [code] No hook can refuse `start_session`. **Holds for a hook before the call**, because one makes the app show its start card. The new session's first prompt can be read and blocked (`first_prompt_block`, hooks/start_check.py:252).
- P5 [measured] Sessions use the printed template. **Fails here.** None of 70 agent briefs had the template's `## Rulings` section, and 14 named a real step.
- P6 [measured] The tool can fill everything from the step. **Fails.** None of 2,116 open steps has a `done_check`. 50 of 103 `doing` steps have a ruling linked by step slug; I did not count rulings that a step's note names.
- P7 [owner, Dec 7] Refuse any brief the tool did not print. **Holds as his ruling** (`own-brief-pointer-a-every-subagent`). This plan departs from it, so he must pick.
- P8 [card] 895 of 1,247 agents started in workflows, and one check had 5 claimed false alarms in 64 refusals. **Unknown.** I did not re-measure either.

## The design

**The spawner writes:** `Step: <slug>` or `PR: <number>`, the task, what not to touch, the check that proves it done, and `Push to:`. Work with neither a step nor a PR writes `Step: none`.

**The tool fills in:**
- From a step: title, why, source, and each linked ruling word for word.
- From a PR: its changed files, the tests for them, and its step if one is found.
- For the role: its lines from the one template. Model, effort, prior-work hits and standing rules are filled today.
- It never invents a check or a fence.

**What only tells:** a missing step line, check, fence or push line. The note goes inside the brief, so the agent gets a safe default: "No push line: push nothing, and report it."

**What refuses:** a `Step:` or ruling id in its own field that is not on the record branch.
- Why: the tool cannot fill from something that does not exist, and the agent would work from a false source.
- Before refusing, it fetches once. The refusal prints the closest real name.
- A failed read says "unknown" and passes. Names in ordinary text or quotes are never judged.
- Today's refusals stay, such as the one for destructive git.
- A brief is never refused for being hand-written, short, or without a step.

**Every kind of start:**

| Start | How it gets the parts | False name |
|---|---|---|
| Agent call | Guard fills the prompt | Refused |
| Cloud session (`create_session`) | Guard fills the prompt | Refused |
| Desktop session (`start_session`, `start_lane`) | Added at its first prompt | Told: do no work, tell the parent |
| Workflow agent | One start line: "If your task names a step, run `brief <slug> --role <role>` first" | `brief` fails, and the agent reports it |

Blind designers and refuters are exempt, because their briefs must hold nothing extra (decisions `blind-briefs-use-a-template` and `plan-refuter`).

**Cost:** about four git reads per start that names a step, plus one fetch on a miss. No model call, file or timer. Each agent also reads the added rulings, and each start gets one more line. The time is unmeasured.

## Order of work

0. **Probe.** Does a workflow agent follow the start line and manage to run `brief`? Does text added at a desktop session's first prompt arrive? Use the standing Haiku grant. If the workflow probe fails, workflow scripts must paste in the printed brief.
1. **One shared filler.** Extend `brief_from_step.py` with the PR and no-step forms, and make it callable by the hooks. Files: that script, `templates/brief.md`, `bin/brief`, `test_brief_from_step.py`. Check: all three forms print, and an unreadable store prints "unknown".
2. **Fill Agent and cloud starts.** File: `hooks/guard_inject.py`, with cases in `test_guard_inject.py`. Check: a two-line brief reaches the agent with its rulings, the round marker stays on line one, and blind and refuter briefs are unchanged.
3. **Cover the other starts.** Files: `hooks/agent_brief.py`, `hooks/start_check.py` and their tests. Check: one live workflow agent and one live desktop session each report the step's ruling id.
4. **Add the refusal last.** File: `hooks/guard_brief.py`. First replay it over recorded briefs. It lands only with zero wrong refusals.
5. **Fix the records.** Rewrite decision `lane-brief-from-step`, rule `roles-brief-contents`, the step's note and the Dec 7 ruling in place.

Tests follow `test-practices`: P2 (red first on an old commit), P3 (a refusal case names its rule), P11 (test the allowed cases too) and P12 (reshape existing cases). Each PR merges on its own green run (`merge-practices` M3).

## Risks

- A spawner can still skip the `Step:` line. The note makes that visible but does not stop it.
- A workflow agent can ignore its start line. This is the weakest cover, and it may be the most common kind of start.
- Rulings reach a brief only when they are linked to the step or named in its note. Filling cannot fix a missing link.
- One call can take only one rewrite, so the fill must share the prior-work block's rewrite.

## Input Needed

Does this blend replace the Dec 7 ruling? Departs from: "the guard that refuses a brief not printed by bin/brief lands last", and the pointer file. I recommend yes. It meets his Dec 6 point, no tokens wasted on hand-writing and then a refusal, and work with no step does not stop. Steps 0 and 1 do not depend on his answer.

## The blend in five lines

1. The session writes only what it alone knows: the step or PR, the task, the limits, the check, and where to push.
2. One shared tool adds the rest by itself: your rulings word for word, the files, the role's rules and the model.
3. If something is missing, the start still goes ahead, and the brief tells the agent the safe thing to do.
4. It refuses only a step or ruling that does not exist, and shows the closest real name.
5. Where a start cannot be refused, the new agent or session is given the parts, or told to fetch them, as it begins.

## Report: refuter, friction (acee6c992192e8e54)

**Verdict: revise.** No option should win as written. A blend beats the lean: **the guard fills the brief in, the brief tool refuses its own bad input, and nothing new is refused at the start.** I read origin/main at 5aa103e079.

**Premises**
1. "a: every start gets the built parts": **fails.** A telling check fills nothing in. The guard already writes a block into Agent and lane briefs (`hooks/guard_inject.py`, `inject`), but never into a Workflow agent's brief (`docs/decisions/spawn-searches-existing-builds.md:63` and `:84`). By the card's count, that is 895 of 1,247 starts.
2. "In workflows a refusal cannot read the brief": **holds in part.** The guard reads a prompt typed literally in the script, and already refuses some. It cannot read one built from a variable (same record, `:75`). How the 895 split is unknown.
3. "b adds the refusal of a step that does not exist": **half built.** The brief tool already exits 1 on a missing step, and exits 3 when the guard's brief checks fail (`brief_from_step.py`, `read_step` and `refused`). Only hand-written briefs would gain. I found no incident of a brief naming a missing step or ruling, so b's benefit is unmeasured.
4. "c stops work that has no step": **holds.** Every role but the refuter needs a step slug (`brief_from_step.py`, `main`).
5. "5 false alarms in 64 refusals": **unknown.** The card does not name the check. The one "64 refusals" figure I found on main is mostly a model rule, about 57 of the 64 (`docs/decisions/haiku-prompt-hooks.md:14`). I cannot say if it is the same 64.

**What the card leaves out**
- **His stronger words.** On Dec 30 at 17:06 he also said (relayed) that sessions should be "forced to use what's mechanically buitl rather than half assing it" (note of step `brief-pointer-from-bin-brief`). Option a alone does not meet that.
- **His real complaint.** On Dec 6 he objected to paying for a hand-written brief even when it is blocked and then fixed. Options b and c both keep that cost, because they act after the writing. Option a does not reduce it either.
- **Who gets told.** A note to the starter after the start is too late. It must land in the new agent's own brief.
- **Broad checks catch little.** The earlier model check of brief contents caught about 2 faults in 3,104 starts, and he had it removed (`docs/decisions/lane-brief-from-step.md:62`). Check only facts that code can look up.

**Best blend: make the right way the shortest way**
1. **At writing.** The starter types one short line: role, step (or a plain task when there is no step), and files. The tool fills in the rest. It refuses a missing step here, where no agent has started and the fix is one word. The no-step form must be built first.
2. **At an Agent or lane start.** The guard expands that short line into the full template. For a hand-written brief, it adds the missing parts it can look up. If a named step or ruling is not found, it writes "not found at <commit>; stop and report if your task depends on it" into the brief. Nothing is refused, so a stale copy or another repo's step costs one line, not a rewrite.
3. **Inside workflows.** The script calls the same tool to make each prompt. The start-of-agent hook (`hooks/agent_brief.py`) can carry one general line as a fallback. Whether that hook fires inside workflows is unverified, so probe it first.
4. **Over time.** Turn one kind of fault into a refusal only after it has caused real harm. Today's refusals stay as they are, such as the one on briefs that order work thrown away. The card should say so, because "only tells" can be read as removing them.

This meets "forced" for Agent and lane starts, because the guard does the filling and nobody can skip it. In workflows it stays voluntary.

**Why not the other blends**
- **By place alone** (refuse where readable, tell elsewhere): it puts the cost on the minority of starts and leaves workflows as they are.
- **By kind of fault (a+b):** the closest rival, and sound in logic. It adds a refusal for a fault nobody has counted, which the brief tool already stops. If he wants a+b, limit the refusal to a step named in the brief's own step line, never an id in the prose, and only after a fresh fetch.

**What the blend gives up**
- A brief with a false reference can still start, with the warning inside it.
- A computed workflow prompt still gets no check of its content.

**Acts the pick must add**
- Expand the short line before the guard's model and round checks run. Today the block is added after them, so those checks would miss the filled text.
- Rewrite the Dec 7 ruling (`own-brief-pointer-a-every-subagent`, still open) if he picks anything but c. Until he does, c is his standing word.

**Input Needed:** put the blend on the card as option d and recommend it, with his "forced" quote shown beside the softer one.

## Report: refuter, safety (a4cc5348758de28f0)

**Verdict: revise.** Lean a does not hold. A blend beats a, b and c, because each option uses one answer for faults that need different answers. I read code at origin/main 5aa103e0792c.

Extra parts in the input, set aside: the viewpoint line and the owner's request for more refuters.

## Premises
1. **"The Dec 7 refusal is older thinking, and his Dec 30 words soften it": fails.** The step note holds words the card leaves out. Owner, 17:06 CST Dec 30: "similarly they're **forced** to use what's mechanically buitl rather than half assing it" (`roadmap/data/steps/brief-pointer-from-bin-brief.json`). Option a undoes that, so the card must show him this quote.
2. **"With a, every start gets the built parts": fails.**
   - The hook that writes text into a prompt covers only Agent and Task calls (`hooks/guard_inject.py`, header).
   - By the card's own count, 895 of 1,247 starts (72%) are in workflows.
   - So the workflow gap counts against a as much as against b.
3. **"In a workflow, a refusal cannot read the brief": holds only in part.**
   - The guard already reads workflow prompts written as plain text in the script (`hooks/guard_rule9.py:226`, `script_agent_calls`). It checks them for destructive git (`_brief_spawns` in `hooks/guard_brief.py`).
   - It cannot read a prompt held in a variable. I found no guard read of a script passed by file path.
   - How the 895 split between these is unknown. Measure that first.
4. **"The check only tells" describes a safe default: fails.** Three brief refusals are live today (`hooks/guard.py:2591-2603`): a claim about main with no probe, no prior-work search, and destructive git. Read literally, a would remove them. The card must say they stay.
5. **"5 claimed false alarms in 64" counts against b: unknown.** I found no source for the count. The card does not name the check. A scan of prose and a lookup of an id fail in different ways, so the rate does not carry over.
6. **"c stops work that has no step": holds today, but it is a matter of order.** The Dec 7 plan puts the refusal last, after a form for work with no step. That form is not built. The refuter form takes a task and a plan only, so this pick could not have been printed.

## Holes in the tool today
Both are in `skills/project-ops/scripts/brief_from_step.py`:
- It prints a brief that still says `<coordinator names the files>` or `<coordinator names the check that proves done>`, and exits 0. That is a wrong brief from the "right" tool.
- A lane brief skips the guard's check. `main()` calls `refused()` only for the other roles.

## Best blend: by kind of fault, at the earliest place, tightened over time

| Fault | What happens | Where |
|---|---|---|
| Blank left in, or a step or ruling that does not exist | Refuse | In the tool, before a brief exists. Again at the start, where the prompt can be read. |
| A standard part is missing | **Fill it in.** Do not warn or refuse. | At the start, for Agent and Task (the rewrite already works there) |
| Vague or thin wording | No new check. A warning is ignored, and a refusal would be a guess. | Leave to review |
| Brief not made by the tool | Refuse, **one role at a time**, only once that role's form covers work with no step | At the start, last |

Three limits keep the refusals honest:
- Look up ids only in the template's own Step and Rulings fields, never in prose. A brief may name a step that is still to be made.
- Fetch the record branch before saying "does not exist". A failed read is unknown, so it passes with a note.
- For workflows, have the script take its prompt from the tool's output. Do not claim that unreadable prompts are covered.

**Why it beats each option:**
- **a:** a warning lands after the brief is written, and the agent still runs on it.
- **b:** it catches false ids but misses blanks and missing parts, which the tool lets through today.
- **c now:** it blocks good work that has no form.
- The blend ends at what he picked on Dec 7, without the stoppage.

**What it gives up:** hand-written briefs stay possible until each role's form lands. Workflow prompts held in variables stay unchecked.

## Build order
1. Make the tool refuse leftover blanks, and check lane briefs too.
2. Add the form for work with no step, and a form for picks.
3. Add the fill, and the id refusal at the start.
4. Turn on "tool-made only" role by role.

Steps 1 and 2 are needed under every option, so they can start before he answers.

## Suggested wording for the owner
"Blend: the tool refuses to print a brief with a blank or a false reference. The start fills in missing standard parts. Hand-written briefs are refused role by role, once that role's form exists. The three refusals live today stay."

**Not checked:** whether a hook inside a workflow agent could read its own brief at its first tool call. If a probe shows it can, that closes most of the workflow gap.

## Report: refuter, mechanics (a6f58e296dc5670cc)

**Verdict: revise.** The lean (a) rests on premises that fail. The better blend is "fill, then refuse only a dead key". The guard already rewrites agent briefs today, so most faults need no refusal.

Code read at origin/main 5aa103e079 (origin/stable is the same commit). "Measured" means I counted this session's own transcripts. That is one session, not a wide sample.

**Extra parts in the input:** the "Measured by a refuter" line and the "5 claimed false alarms in 64" line are notes. I judged without them. I found no source for the 5 in 64, so it is unknown.

## What a hook can see and change

| Start | See the brief | Fill it | Refuse it |
|---|---|---|---|
| Agent tool | yes | **yes, live now**: `spawn_fill` sets model and effort (hooks/guard_agent_spawn.py:480), and `inject` appends text to the prompt (hooks/guard_inject.py:294-295). Measured: 16 of 37 agents got the guard's block in their first prompt | yes |
| Workflow `agent()` | partly: a literal prompt is read, a variable or joined one is not (hooks/guard_rule9.py:226-234). Measured: 24 of 38 calls readable | the prompt: not built, and whether a script can be rewritten is unmeasured. **Added context: yes.** Measured: 33 of 33 workflow agents got the start hook's rules | yes, for readable prompts (hooks/guard_brief.py:447-451) |
| Cloud `create_session`, lane brief by message | yes | built (hooks/guard_inject.py:229-258). The probe used a throwaway tool, not the real connector (docs/decisions/spawn-searches-existing-builds.md:83) | yes |
| `start_lane` | yes, in our own mod | not built, but the mod builds the arguments itself (mods/start-lane/hooks/register.mjs:45-54) | yes, by our mods |
| Desktop `start_session` | not in a PreToolUse hook: listing it there brings back the "Allow" card (decision `start-session-not-pretooluse`) | unmeasured | yes, by the session-board mod (mods/session-board/hooks/register.mjs:196-201) |

## Premises

1. **"The check only tells, or it also refuses": fails.** There is a third act, fill. The Dec 7 plan listed the Agent rewrite as unmeasured (plans/brief-pointer-from-bin-brief.md:55-59 and :110). It has since shipped. The owner chose C without that fact.
2. **(a) "every start gets the built parts": fails.** The tool only prints a brief for whoever runs it (skills/project-ops/scripts/brief_from_step.py). No hook calls it to fill a call. Under (a), a hand-written brief stays hand-written.
3. **(a) "no good brief stopped": fails.** The guard already refuses briefs on three checks (hooks/guard_brief.py:478-480). Option (a) does not say whether those stay.
4. **"A refusal cannot read a workflow brief": holds only in part.** See the table.
5. **(b) "provably wrong": fails for free text.** A brief may name a step it asks the agent to create, or a record in another repo. It holds for one `Step:` line that the tool itself must look up. The printer already stops there (`read_step`, exit 1).
6. **(c) "work with no step stops": holds only if the refusal lands before the no-step form.** The ruling already puts the refusal last. C's lasting faults are different: it cannot cover unreadable workflow prompts, and each refusal makes the session write the brief twice. That waste is what the owner complained about.

## Best blend

1. **Short form in.** The session writes only what a tool cannot know: `Step:` (or none), the task, the files and what not to touch.
2. **The hook fills the rest** on Agent, `create_session` and `start_lane` calls. It adds the step's facts, the rulings word for word and the tests for the named files, through the same printer. With no step, it fills the role parts and says "Rulings: unknown (no step)". Nothing is refused.
3. **Workflows and desktop starts pull it.** Add one line to the agent start hook: "If your brief has a `Step:` line, run `bin/brief <step> --role <yours>` first." That hook reaches workflow agents. It cannot fill per task, because its documented payload has no prompt (plan line 75). A desktop session needs the same line from its own start hook. Named weakness: this is an instruction, not a force.
4. **Refuse one thing only:** a `Step:` line whose step does not exist, after a fresh fetch and with the store readable. An unreadable store passes and says "unknown".
5. **Tell, never refuse,** on everything else, such as a leftover `<coordinator names ...>` blank. No hook or merge code reads those blanks today.

This keeps A's "no good brief stopped", B's "no dead reference" and C's "sessions stop hand-writing". It drops C's hash-named files, pointer prompts and "refuse any other brief" guard.

**What it gives up:** a session can still write a long brief by hand. The hook adds the facts but does not save those tokens. The Dec 7 plan raised this against a rewrite (line 25). The short form answers it only if sessions use it.

## Build gaps no option names

- **Order.** `inject` runs after the checks (hooks/guard_handoff.py:1264-1275). The fill must sit beside `spawn_fill`, before them (hooks/guard.py:2372-2382), or the filled text goes unchecked.
- **False markers.** The guard reads round markers on any unfenced line (docs/decisions/lane-brief-from-step.md:61). A quoted ruling that holds "Round 3 of 3" could change the model checks. Fence the filled rulings.
- **One rewrite per call.** A message with a clock mark is already rewritten by another hook, so it gets no fill (docs/decisions/spawn-searches-existing-builds.md:82).
- **`start_lane`.** The session-board mod matches the inner start by equal prompt (mods/session-board/hooks/lib.mjs:409). If the prompt is filled inside `start_lane`, that match fails and the brakes run twice.
- **Cost.** Each filled start with a step adds four git reads, plus one process per named file.

## Input Needed

This changes the owner's Dec 7 pick (ruling `own-brief-pointer-a-every-subagent`), so it needs his word. Suggested question: "The hook can now fill the brief itself. Replace 'refuse any brief the tool did not make' with 'fill every brief it can, and refuse only a step that does not exist'?" Recommend yes.

**Probe before building:** can a hook rewrite a Workflow script? If yes, item 3 becomes a real fill for readable workflow prompts.
