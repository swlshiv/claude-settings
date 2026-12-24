# A workflow agent's worktree can stay after the agent ends

- **What.** A `wf_<run>-<n>` tree follows the agent rules less far than an `agent-<id>` tree, because its name holds no agent id. Three limits.
  1. The reaper stops no process inside it by marker (`sweep.agent_tree_id` answers None). Stopping a workflow agent's leftover programs by folder must stay unbuilt: the one kind of program seen standing in an ended folder is the CI-wake watcher, which must not be stopped. Cases in `janitor/test_sweep.py` pin that a tree with a process inside is kept and the watcher runs on.
  2. The reaper proves no `wf_` agent finished (`agent_finished` takes only `agent-` names), so a tree under a live host's lock stays at agent end. This is a short wait, not a lasting limit: the app removes a `wf_` folder's host lock itself, 0.8 to 10 s after the agent's end record. The lock is live only at the hook's own moment, and the next agent end or sweep sees an unlocked folder.
  3. A dead host's lock in the clock-ticks form (Linux) also stays, because only a finished proof frees it. The id to use for that proof is in the SubagentStop payload, or in the run's `subagents/workflows/<run>/journal.jsonl`.
- **Measured.** The app's lock removal (limit 2) and the programs seen in ended folders (limit 1): measured by the Banchi design pass session on 71 ended workflow agents on 2026-12-23, not re-measured here.
- **Where.** `janitor/sweep.py` and `janitor/agent_end_reap.py`.
- **Decision.** `agent-end-reap-stops-what-a-finished-agent-left` (what an agent end stops and removes).
- **Retire.** Not built. It closes when a sweep frees a dead host's clock-ticks lock on a `wf_` tree, shown by a case in `janitor/test_sweep.py`.
