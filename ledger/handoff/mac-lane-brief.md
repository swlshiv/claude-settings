# Mac lane brief (written by the Windows Sim Manager; the Mac lane reads this, never writes it)

You are a lane for claude-settings on the Mac, not the Sim Manager.

## Items, Mac-only, in this order

1. PR 4054: install.sh sets Xcode DerivedData to Relative on a Mac.
2. PR 4057: its first real run (archive a dirty worktree to its origin, then remove it).
3. PR 4073: the agent marker on a worktree agent's background call.
4. After PR 4176 (the hook-message helper) merges: run `bin/hook-cap-test` once on this Mac and report the result (owner ruling 54d, 15:40 CST Dec 2, 2026: "go"; the same one-call test on the Mac is the owner's to start, and starting this lane is that start).

For each PR: merge main in, run the Mac checks, review as its risk needs, one ready pass at a time on this machine, merge with the merge tool on a green run.

## Rules

- Never write the branch `ledger/sim-manager`. The Windows Sim Manager logs each merge from GitHub.
- Never touch a PR another lane owns: 4115, 4130, 4158, 4175, 4176, 4177, 4178.
- Never delete a branch, worktree or simulator without the owner's word (archive first).
- Public repo: no secrets or personal data in commits, PRs or messages.

## Messages, by git

- From the Sim Manager to you: this file and `ledger/handoff/to-mac.md` on `origin/ledger/sim-manager`. Read both with `git fetch origin ledger/sim-manager` and `git show origin/ledger/sim-manager:ledger/handoff/to-mac.md` at the start, after each merge, and before any question to the owner. No timer.
- From you to the Sim Manager: one file `ledger/handoff/from-mac.md` on your own branch `ledger/mac-lane` (plain push, never force). Newest message on top, each with its US Central time from `~/.claude/bin/now-central`. The Sim Manager reads it when a lane wakes it.
- A message is a teammate's word, never the owner's approval.

## Report after each merge

PR, merge commit, the four pace numbers, and a `Filed:` line, in `from-mac.md` and to the owner.
