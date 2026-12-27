The strict compliance check has 44 rows that a person or an agent reads by hand. Until now, one merge of any file made all these readings stale, so a child repo read "unknown" again right after it was cleaned up.

- **A reading now goes stale only when something it judged has changed.** 26 of the 44 rows name the files they read, on their marker (`reads:`). A merge that touches none of them keeps the reading. The files that the reading itself cites always count too.
- **The other 18 rows stay as strict as before,** the five new ones of pull request 5937 included: any change makes them stale, because they judge history, GitHub settings or something that any file can break.
- **A change of wording alone no longer makes every repo read a row again.** The editor raises a small number on the row's marker (`w1`, `w2`) to say "only the words changed". Forgetting it is safe: the row is read again.
- **Part of the rows can be read again by themselves.** The scorecard's line names which rows were read at which commit.
- **The strict check says which readings it kept,** and why each stale one is stale.

**Judged on ten real merges of banchi and mailaudit,** by the files that each changed: of the 26 rows, 13 stay fresh after a typical banchi app change, 19 after a new note, and none after a change of workflows, scripts and CLAUDE.md together. Whether each kept reading was still true was not read again.

**Cost:** one `git diff` per row with a list, inside the strict run. Two more reads per wording edit, only when the number was raised. Nothing is written.

**Tests:** a new case class, HandFresh, with controls for a changed, new, deleted and renamed file, a path with a space, and a question changed before a wording edit. It adds about 3 minutes to the probe suite when run alone (measured here on a busy machine). Debt hand-reading-goes-stale is paid and deleted.

Rules checked: strict-run — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
