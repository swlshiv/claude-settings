# The reviewed merge rule admits a write to any path

- **What.** The rule `Bash(bin/merge --reviewed *)` admits `--reviewed --ledger --live FILE --verdicts FILE --out PATH`. The `*` also admits `--ledger`, which is not a read-only mode. `merge/merge.py` then writes the ledger to `--out` at any path, with no prompt. Fix options: narrow the rule, or have the tool refuse `--out` outside a temp dir. Owner call pending.
- **Where.** `settings.json` `permissions.allow`: the `Bash(bin/merge --reviewed *)` rule and its `Bash(~/.claude/bin/merge --reviewed *)` twin. `merge/merge.py`: the `--ledger` and `--out` flags.
- **Decision.** `auto-mode-owner-acts` (which acts auto mode allows with no ask).
- **Retire.** Closes when the rule no longer admits `--ledger` or `--out`, or the tool refuses `--out` outside a temp dir. Check: `hooks/test_auto_mode_allow.py`, once it holds a case that fails on today's rule. The test passes today, so a builder adds that case first.
