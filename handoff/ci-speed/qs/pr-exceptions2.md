A strict compliance run now reads one list of named exceptions, `lint/compliance_exceptions.json`. The list is empty, so every verdict stays as it is today.

- **Where it lives.** In claude-settings only. A child repo cannot write its own exception: that stays a miss.
- **What a row does.** It excuses one item, at one grade, in one repo. The line still prints, as `excepted: … (grant <date>)`. For the `shared` row it excuses only the files that the row names, so a new shared file is still a miss.
- **What fails.** A row name or a repo that nothing knows, a missing or undated grant, a file that is not valid JSON, and a row whose item now passes, with the remedy "delete the row".
- **The ruling.** Decision `strict-run` holds the owner's words of 19:32 CST Dec 24, 2026, and the four conditions they set. No row for degen exists until two refuters agree.

It includes the text of PR 5793, which is in the merge queue. The small findings of the review are queued for the next lane on these rows.

It replaces PR 5806. The files are the same. The last commit there changed a test file and its message did not name the red run, so the check refused it. The fix check read that commit, `da82662889`; `894eb5ab71` here holds the same tree.

Rules checked: strict-run — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
