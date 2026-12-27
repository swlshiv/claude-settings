A read-only agent, such as a reviewer, may not write files. The guard read only shell redirects and write commands, so a plain reading command could still write through an option: `git show --output=notes.txt` made a file and passed.

- **A git option that writes a file or runs a program is now refused in a read-only shell:** `--output`, `format-patch` without `--stdout`, `archive -o`, `bundle create` to a file, `grep -O`, and an external diff program.
- **Reading stays open:** the scratchpad, `/dev/null` and `/dev/stdout` pass, and so does the same text inside a quote, a search pattern or a path after `--`.
- **The refusal names the option** and points at the scratchpad.
- **A builder or a session is not affected.** Only read-only agents are judged.

**Named limits, in decision readonly-agent-moves-no-checkout:** `git difftool -x`, `rg --pre` and a program set through git's config are not covered. They pass today too, and a reviewer is unlikely to type one by mistake.

**Tests:** 51 cases, red before and green after, beside the look-alikes that must pass. Three planted faults each turn a case red.

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
