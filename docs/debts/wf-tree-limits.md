# A Workflow helper's worktree can stay after its helper ends

- **What.** A `wf_<run>-<n>` tree follows the agent rules less far than an `agent-<id>` tree, because its name holds no agent id. Three limits. The reaper stops no process inside it by marker (`sweep.agent_tree_id` answers None). The reaper proves no `wf_` helper finished (`agent_finished` takes only `agent-` names), so a tree under a live host's lock stays at agent end. A dead host's lock in the clock-ticks form (Linux) also stays, because only that proof frees it. The id to use is in the SubagentStop payload, or in the run's `subagents/workflows/<run>/journal.jsonl`.
- **Where.** `janitor/sweep.py` and `janitor/agent_end_reap.py`.
- **Decision.** `agent-end-reap-stops-what-a-finished-agent-left` (what an agent end stops and removes).
- **Retire.** Not built. It closes when a later agent end removes a finished helper's locked `wf_` tree, shown by a case in `janitor/test_sweep.py`.
