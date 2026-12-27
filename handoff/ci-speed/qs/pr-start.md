A child repo now says at session start what it lacks, so nobody has to run the compliance check to find out.

- **One line on missing setup.** `child repo: N setup item(s) missing: <names>`, with the command that prints each item and its fix. It prints only when something is missing. The items: no entry in `docs/children.txt`, no layout extras, no `kind`, no stamp settings, a merge that runs no test, a claude-settings file fetched at a fixed commit with no reason beside it. The probe group is `lag` in `lint/compliance_probes.py`. Strict does not count it yet, and the record says so.
- **One line on standing grants.** The grants sit in claude-settings' own project file, which loads there only. In every other repo of the owner a session now sees their names and where to read them.
- **A failed cloud install says so.** The session reads a notice that no rule or guard is active. A later good install replaces it.
- **`arrives.md`** lists all three.

Tried on six child repos from a copied install, which is how a cloud session runs it: banchi 1 item, mailaudit 2, home 3, ios-adblock 2, degen 2, q_max 1.

Cost: one Python start per session start. On banchi the hook comment states 0.45 s. The last review measured 0.96 to 1.26 s with the machine at three times its load, and a run past 2 s prints `unknown` instead of holding the start.

Rules checked: strict-run — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
