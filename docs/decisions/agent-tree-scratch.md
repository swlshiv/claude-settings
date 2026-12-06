# An agent's scratch files go in the scratchpad, never in a git folder

## The question

Where does an agent write a throwaway file, such as a PR body or a one-off script, so that its worktree stays clean?

## The ruling

Owner, 22:49 CST Dec 2, 2026 (gripe fix, item 1 of 62a): refuse the write, and point the agent to the session scratchpad.

Guard rule `agent-tree-scratch` in `hooks/guard_agent_tree_scratch.py` refuses a call that has a valid `agent_id` and writes one of these names inside a git folder (the nearest ancestor of the target that holds a `.git` entry):

- `pr-body*.md` at any depth.
- Anything under `.tmp/`.
- A `.sh` file under `tmp/` at the folder's root.
- Anything under `.claude/tmp/`.

The write forms are a Write or Edit, and a shell redirect, an append, a heredoc, `tee`, `sed -i` and the other write forms `_shell_write_hit` reads (it follows a leading `cd`). The refusal names the session scratchpad as the place to write, and a PR body goes there with `--body-file`.

Scope pick, made by the orchestrator and open to the owner: the rule covers any git folder, the primary checkout included. Scratch belongs in the scratchpad everywhere, so the rule does not ask where the agent's own worktree is.

Passes: a call with no `agent_id` (the top-level session), a read, a write outside every git folder (the scratchpad), `rm` of a scratch name (cleanup), an `mv` of a scratch name to a non-scratch name (the move into the scratchpad), a file the checkout already tracks, and any name outside the list (`tools/tmp.sh`, `lint/tmp_sweep.py`, `docs/pr-body.txt`).

## The mistake and the harm

Mistake: agents wrote PR bodies and one-off scripts into their own worktrees (`pr-body*.md`, `.tmp/`, `tmp/*.sh`, `.claude/tmp/`) instead of the session scratchpad.

Harm: six worktrees under `.claude/worktrees/` held such files from Nov 23 to 26, 2026. Each tree stayed dirty, and the sweep for PR 4057 refused a dirty tree, so it stopped. A person then had to read each tree before anything could be removed.

## Named limits

- A file the checkout already tracks passes, for a Write, an Edit and a shell write alike (the orchestrator's pick, open to the owner): a tracked file is not scratch, and editing it leaves no stray file. `docs/notes/pr-body-powershell-session.md` and `docs/notes/pr-body-ps-vars-unmeasured.md` are tracked, so an edit of either passes. A new untracked file with a scratch name, `pr-body-*.md` included, is still refused. The check reads the checkout's index with one `git ls-files`, and only for a path that already has a scratch name. A failed read (git error, timeout) refuses; it never passes.
- A write the guard does not read as a write passes: a script that writes the file itself, a `touch`, an `mkdir`.
- A path that reaches a git folder by a symlink is judged by its real location.
- An owner override lifts the refusal.

Kind: process
Home: hooks/guard_agent_tree_scratch.py
