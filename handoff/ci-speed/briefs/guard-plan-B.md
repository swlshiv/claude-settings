# Plan B. scratchpad-owner: agents of one session pick the same file name in the shared scratchpad

**The refuter's changes win over the plan where they differ.**

## protects

Read at origin/main 69a0eabe00. Decision scratchpad-owner (an agent runs only its own read copy of a scratchpad file, and never overwrites another agent's).

Incidents:
- 2026-11-08 06:57 CST: a builder ran probe2.py, a script another agent had left in the scratchpad.
- 2026-11-08, PR 1931: a test-author took its commit message from a file another agent had overwritten.
- 2026-11-21: five agents overwrote one file in turn. A banchi agent then ran `git push origin --delete` with the 18 branch names a degen agent had left in a shared file.
- 2026-11-12 04:05 CST: a builder ran `rm -rf` on another agent's folder.

Owner rulings:
- 2026-11-23 10:28 CST: "Make it a refusal with the deny message saying why and what to do to be correct".
- 2026-11-23 10:49 CST (paraphrased in the record, no quote): a refusal tells the agent what to do when the refusal itself looks wrong.
- 2026-11-23 11:07 CST: "scratchpad run form: refuse".

PREMISES
- "All helpers of a workflow run share one scratchpad folder": HOLDS, and it is wider. Every agent of the whole SESSION shares it (note scratchpad-shared-per-session). In this session's log, agents were refused for files written by agents of earlier workflow runs.
- "Two that pick the same file name collide": HOLDS. Measured here: 19 refusals in ~/.claude/guard.log (15 overwrites, 2 runs, 2 folder removals). The names were generic: edit.py, edit2.py, ed.py, probe.py, cp.py, run.sh, clones.py, exc_cases.py, inst, delivery.
- "A folder for each helper would end it": HOLDS for agents that use the folder. How many will is unmeasured.
- The record's reason against per-agent folders ("the agent cannot read it [its agent_id], so a brief cannot name a folder for it"): FAILS. The SubagentStart hook gets agent_id and already uses it (hooks/agent_brief.py main, the mark_role call). Its text reaches the agent before its first prompt. This sentence is a session's reasoning, not an owner ruling.
- Mac count of 228: unknown. guard-friction-lines.md does not exist yet, so I tested against this session's own refused calls.
- Word: GLOSSARY.md says "agent", not "helper".

## cause

The guard judges correctly. The defect is upstream: nothing gives an agent a name of its own.
- hooks/guard_scratchpad_owner.py, scratchpad_owner_write: refuses when a file's record names another agent. The record lives as long as the file (hooks/guard_shared_tree.py:688, scratchpad_writer_of). So one agent's edit.py blocks that name for every later agent of the session, for hours.
- hooks/agent_brief.py, READONLY_WRITE_LINE: names "your session's scratchpad folder" and never says it is shared. Writing agents get no scratchpad line at all.
- SCRATCHPAD_OVERWRITE_REASON says "a fresh file name". The next generic name can collide again.

## change

Keep every refusal. Give each agent its own folder by default, named by its agent_id.

1. hooks/agent_brief.py: for every agent type, add one line when the payload's agent_id matches AGENT_ID (the constant in hooks/guard_checkout.py:192; import it, do not copy it): "Every agent of this session shares the scratchpad. Keep your own files in a folder of your own there, named <agent_id>; make it with mkdir -p." With no valid id, leave the line out. Use the id only, not a full path: it is unknown whether the SubagentStart payload holds scratchpad_dir, and the id form does not need it. The hook makes no folder, so there is no new file and no new process.

2. hooks/guard_scratchpad_owner.py: the overwrite and run refusals name the same folder in the remedy: "write your own file in your own folder in the scratchpad, named <agent_id>". The agent_id comes from the call's payload. Do not print the scratchpad path or the refused file: spo_refused in tests/guard/s34371-scratchpad-owner.py bans both. Leave SCRATCHPAD_FOLDER_REASON as it is.

3. docs/decisions/scratchpad-owner.md: rewrite in place the last bullet of The check ("Why a guard, not one scratch folder per agent" ... "The remedy names no per-agent folder"). Say: the agent gets its folder at start, and the guard stays as the check. docs/decisions/agents-get-standing-rules.md: name the new line.

Order: test-author's red cases, then code, then records. Done when the named cases go red on the old commit through bin/red-run, then green (test-practices P2 and P3).

Not covered:
- An agent handed an ended agent's file (note scratchpad-owner-ended-agent) is still refused.
- A brief that gives two agents the same path still collides.

Risk: the brief must stay under LINE_LIMIT = 21 lines (hooks/test_agent_brief.py:207). By my count a writing agent's brief is already near 20. The test-author raises the limit by one, or the line folds into an existing one.

## red cases

- hooks/test_agent_brief.py, remold the line-set cases: a payload with agent_id a1b2c3 gives every agent type exactly one line that names the folder a1b2c3 and says the scratchpad is shared. Red today: no such line.
- hooks/test_agent_brief.py: a payload with no agent_id, or with `../x`, gives no folder line, and the rest of the brief still prints.
- tests/guard/s34371-scratchpad-owner.py, remold the overwrite and run refusal cases: the reason holds the calling agent's id as its folder name, and still holds neither the scratchpad path nor the file name. Red today.
- Green controls, same file: agents A and B each write edit.py in their own folder, run it and `rm -rf` that folder, and all pass. Agent B writing over, running or removing a file in A's folder is still refused.
- Case-mutant pair (P3): dropping the brief line, or putting the writer's id in the remedy instead of the caller's, turns the named case red.

## bypass

A reviewer will first have agent B write into, run from or `rm -rf` agent A's folder. That stays refused, because records are per file and the folder name grants nothing. The rule must never pass a write just because its path holds the caller's id. Next, an agent_id with `../` in it: AGENT_ID blocks it. The known unseen writes (touch, curl -o, dd) stay as recorded in note scratchpad-owner-rare-writes; this change neither widens nor closes them.

## files

- hooks/agent_brief.py
- hooks/guard_scratchpad_owner.py
- hooks/test_agent_brief.py
- tests/guard/s34371-scratchpad-owner.py
- hooks/mutate_guard.py (scratchpad-owner rows from line 2031, only if an anchor text moves)
- docs/decisions/scratchpad-owner.md
- docs/decisions/agents-get-standing-rules.md
- Overlap with the other session's guard_core.py, guard_frozen.py, guard_readonly.py and guard_paths.py: none edited. guard_scratchpad_owner.py imports _shell_write_hit from guard_frozen.py and names from guard_paths.py, so rerun family scratchpad-owner after that branch lands.

# Refuter: holds with changes

- Read at origin/main 69a0eabe00. The direction holds and goes against no owner ruling. The sentence it reverses ("Why a guard, not one scratch folder per agent") carries no owner quote in decision scratchpad-owner, so there is no owner question.
- Premise "the agent cannot read its agent_id, so no folder can be named": the plan is right that it fails. hooks/agent_brief.py:229 already passes the SubagentStart agent_id to mark_role, and the hook's text reaches the agent before its first prompt.
- Premise "19 refusals in this session, 15 overwrites, 2 runs, 2 folder removals": holds. I counted the same in /root/.claude/guard.log.
- GAP, a file is missing. The run refusal is not raised in hooks/guard_scratchpad_owner.py. It is raised in hooks/guard.py:2655 with the constant SCRATCHPAD_OWNER_REASON. A remedy that prints the caller's agent_id must change guard.py too, and the plan's file list omits guard.py. The rule header at guard.py:415-422 also describes the reason.
- GAP, the proposed wording breaks existing cases. "Write your own file in your own folder in the scratchpad, named <agent_id>" holds no "fresh name" or "new name". tests/guard/s34371-scratchpad-owner.py:1653 (SPO_FRESH_NAME) requires it. It is read by cases "remedy 1", "remedy 2", "message 2" and "message run 2" (lines 1676, 1764-1766, 1795, 1890). The plan names none of them. Keep "under a fresh file name" in the text, or have the test-author re-point those cases.
- The run remedy must also keep "read the file" and "run that copy" (test lines 1890-1898). The plan's shared wording drops both.
- LINE_LIMIT risk: confirmed. A writing agent's brief measured 19 lines in this repo, with no cite line. The check wants fewer than 21 (hooks/test_agent_brief.py:207 and :783). A repo with a cite form is at 20, so one more line goes red there. Fold the text into an existing line, or raise the limit.
- Bypass: none found by reading. Records stay per file, keyed by real path (scratchpad_writer_record in hooks/guard_shared_tree.py), and the folder name grants nothing. The AGENT_ID pattern (hooks/guard_checkout.py:192) blocks `../`.
- Load failure: the import of AGENT_ID needs its own try block, as RESET_BAN has in agent_brief.py. Otherwise a guard_checkout that fails to load drops the whole brief, not only this line. The plan does not say so.
- Unknown: whether agents follow the start line, and the Mac's count of 228. A brief that hands two agents one path still collides, as the plan says.

## simpler route

Do step 1 (the start line with the id) and make the refusal change a constant-text change only: "write your own file under a fresh file name in your own folder in the scratchpad (your start rules name it)". That needs no agent_id in the reason, no edit to hooks/guard.py, no re-pointed fresh-name cases and no "writer's id instead of caller's" mutant. It gives up printing the exact folder name in the refusal, which matters only to an agent that no longer has its start text.
