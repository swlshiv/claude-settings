# A read-only agent moves no checkout it does not own

## The ruling

Rule `readonly-shell-write` in `hooks/guard_readonly.py` also refuses two things when a read-only agent runs them in a folder it did not make: a git verb that changes files or a branch, and `gh pr checkout`. The agent types are the `READ_ONLY` set of `hooks/agent_brief.py` (reviewer, Explore, Plan, claude-code-guide, design-reviewer, refuter). A plugin prefix is dropped. The verbs are `SESSION_HOME_GIT_VERBS` of `hooks/guard_checkout.py`, read from that constant and never copied (rule `building-allow-list-is-the-constant`). A stash read (`STASH_READ_ACTIONS`: list, show, help, create) and a `clean` that deletes nothing pass. The check is `shell_hit(call)`, which the dispatcher already calls for each shell call, so no line of `hooks/guard.py` changes. A `git -C` folder that holds a variable or a substitution is refused, even when an assignment in the call names the agent's own. A `cd` to a variable is read when a plain assignment earlier in the call set it, and judged as that literal folder; an unassigned variable or a substitution is refused. A `cd` into a folder that does not exist counts as that folder only when two things hold: an earlier `mkdir`, `git clone` or `git init` of the same call makes it, and only `&&` or `|` joins the `cd` to the command judged. In every other case the folder is unknown and refused. `gh co`, gh's default alias, is read as `gh pr checkout`. `session-home` and `other-checkout` still pass an unknown folder. Rule `readonly-shell-write` reads the verb's own folder (a leading `cd`, or `git -C <path>`), a `bash -c` or `ssh` text, and each `$( )` text, in Bash and PowerShell.

- A folder the agent made passes: its own recorded home (`agent_worktree_home`, status "home"), its own red-run folder (`_own_red_run`), a repo under the temp folder, and its own session's scratchpad. A "no-record" or "unknown" home gives no home, so only the other three places pass.
- A call with no `agent_id`, a builder, and any agent type outside `READ_ONLY` are not judged. If `READ_ONLY` fails to load, every agent is judged (fail closed, as `readonly_agent` in `hooks/guard.py` does).
- `git worktree add` is not a second arm here. `hand_made_worktree_hit` already refuses it, and it runs first.
- An owner override lifts it, as it lifts the rest of the rule (`owner-override`).

## Git options that write a file or run a program

The same rule refuses these from the same agent types, in `_git_option_hit` of `hooks/guard_readonly.py`, also in `bash -c`, `$( )`, `ssh` and PowerShell:

- `--output` on a git command that takes the diff options (`GIT_DIFF_OPTION_VERBS`).
- `format-patch` without `--stdout`, or with `-o` or `--output-directory`.
- `archive -o` and `--output`, and `bundle create` of a file.
- `grep -O` and `--open-files-in-pager`, which run a pager program.
- `--ext-diff`, and `-c diff.external=` on `diff` without `--no-ext-diff`, which run a program.

A file in the agent's own scratchpad, `/dev/null` or a stream passes, as for a redirect. `git -C` and `cd` set where a relative file lands. `bundle create -` passes. Text after `--` and the value of `--grep`, `-S`, `-G`, `--author` or `--committer` is not read as an option. `git difftool` is not judged: its `-x` still runs a program.

The mistake (2026-12-26): a reviewer ran `git show --output=merged_show.txt` in the lead's main checkout on the owner's Mac, and an empty file stood in the tree (mail `c847c6bda519`).

## The mistake and the harm

About 10:44 CST on 2026-11-30, an Explore agent (Sonnet; its brief began `Audit:` and said read-only, no git write, do not switch branch) ran `git checkout -q --detach` in a checkout that another session owned. No hook refused it. HEAD sat detached on main's commit for about 5 minutes, the tree clean, until that session ran `git switch main`. Harm: a switch under another session's live test run changes the code that run reads, so a green or red result describes code the owner never ran.

Why no rule fired (read from the code at origin/main of that day; the agent's cwd is inferred): `two-worktrees` reads only `-B`, `-C`, `--ignore-other-worktrees` and a forced add, and `--detach` names no branch. `other-checkout` compares the target with the checkout that holds the cwd, and an agent with no isolation most likely stood in that very checkout. `worktree-home` allows every call of an agent with no home record. `session-home` returns at once for any call with an `agent_id`. `readonly-shell-write` read only redirects, `tee`, `touch` and `mktemp`. `shared-tree` judges lost work, and a clean tree lost none. The SubagentStart rules forbid stash, a hard reset and a path checkout, not a branch switch.

Test (`guard-guards-mistakes-only`): could Claude do this by mistake in normal work? Yes, once an audit brief says "look at the code at main". So the guard covers it.

## False alarms it can raise

- An Explore, Plan or refuter agent told to "check out the head". Intended. The remedy points at `git show <rev>:<path>`, `git diff` and `git log`, which need no switch, and at `bin/red-run` for a reviewer's check on another revision.
- A read-only agent whose home record cannot be read (status "unknown") and which switches its own worktree: refused unless the folder is temp, its scratchpad or its red-run folder. A design-reviewer in its own tool-made worktree (`agent-<agent_id>`) has a record, so it passes. A reviewer has no worktree of its own: it shares its caller's checkout.
- A read-only agent in a linked worktree not named `agent-<agent_id>`, such as one made by EnterWorktree, reads as "no-record", so its git writes there are refused. Agent spawns with `isolation: worktree` get the `agent-<agent_id>` name, so normal work does not hit this.
- A verb-level read of a refused verb, such as `git switch --help`, `git apply --check` or `gh pr checkout --help`, is refused: only stash and clean read their arguments.
- An unquoted `git checkout` word after another command word (`echo git checkout x`) is read as the verb, as `session-home` reads it. Quoted text is not.
- A `cd` into a new temp folder, then `;` or a newline, then a git write in one call, such as `mkdir -p T/new; cd T/new && git init -q; git commit --allow-empty -m x`. The write runs in the throwaway folder, so the refusal is false. Debt `readonly-cd-join-remedy` (the remedy is `&&`, not `;`).
- A failed `READ_ONLY` load judges builders with no isolation too.

Not hit: a read-only agent in its recorded home or red-run folder, a builder in its worktree, the main session, a throwaway repo under the temp folder or the agent's scratchpad, and every git read that only prints (`show`, `diff`, `log`, `status`, `blame`, `fetch`, `stash list`, `worktree list`, `-h`).

## The duplicate, and why

`_read_only_agent` in `hooks/guard_readonly.py` repeats the role gate `readonly_agent` in `hooks/guard.py` (rule `building-one-home-per-capability`). Reason: a family module cannot import `hooks/guard.py` (it loads the modules), and `hooks/guard.py` is out of this change's slot while the guard-split pull request (PR 4107) edits it. Both read `READ_ONLY` from `agent_brief.py`, the one home of the role list, so the list is not copied. The dedupe is queued on Sim Manager's open sheet for after that pull request lands. In the dedupe, `hooks/guard.py` calls the family's gate, or the gate moves to a shared home, and one copy goes.

## Cost

Text work inside the guard call already running, for a shell call that holds `git` or `gh` and comes from a read-only agent. Git reads (the primary checkout, and the agent's home record) and a first-call home-record write by `agent_worktree_home` happen only when such an agent runs a git write verb or `gh pr checkout` outside the temp folder and its scratchpad. No new process, log or timer.

Kind: process
Home: hooks/guard_readonly.py
Check: tests/guard/s42841-readonly-shell-write.py
