# Lane `lane/readonly-git-output`: a read-only shell cannot write a file through a git option

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: today's origin/main.

**The gap.** Rule `readonly-shell-write`, hooks/guard_readonly.py. The compliance session holds that file and gave this change to this lane (mail d1c8455567fb, 17:15 CST Dec 26, 2026). A reviewer, whose shell is for reads only, ran `git show --output=merged_show.txt …` in the lead's main checkout on the owner's Mac. The guard let it pass, and an empty file stood in the tree (mail c847c6bda519).

**The work.** On the read-only list, a git call that writes a file through an option is refused:
- `--output=<file>` and `--output <file>` on `git show`, `git diff`, `git log`, and on every other listed git command that takes git's diff options (`diff-tree`, `diff-index`, `diff-files`, `stash show`, `whatchanged`, `range-diff`): read git's own docs for which take it, and look for the unambiguous short spellings that git accepts (`--outpu=x`).
- `git format-patch` writes files in any case, but for `--stdout`: if the list lets it pass today, refuse it unless `--stdout` stands there and no `-o`/`--output-directory`.
- Look for the same class on the list: `git bundle create`, `git archive -o`/`--output`, `git grep -O` (opens a pager command), `git diff --ext-diff` or `-c diff.external=` (runs a program), and the other tools that the list calls read-only and that take an output option (`sort -o`, `tree -o`, `curl -o`, `jq` has none). Refuse only what really writes or runs; name each in a case. Where the list does not hold a command at all, add nothing.
- The refusal names the option and the way out: print to the shell, or write to the agent's scratch folder where the rule allows that already.

**The false alarm to avoid:** a path or a pattern that only looks like the option (`git log -- '--output'`, `git log --grep='--output=x'`), and a read of a branch whose name holds the word.

**Files.** hooks/guard_readonly.py, its cases and its planted faults.

**Records.** The rule's decision, in place, where its list of what passes is not true any more.

**Done when:** each write above is red first (it passes today) and refused after; the look-alikes pass.
