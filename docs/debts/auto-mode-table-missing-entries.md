# The auto-mode table lacks about 25 allow entries

- **What.** The "Current entries" table in the auto-mode record has no row for about 25 entries in `settings.json` `autoMode.allow`. The count comes from the PR 4133 lane note and was not re-counted.
- **Where.** `docs/decisions/auto-mode-owner-acts.md` line 19 (the table); `settings.json` `autoMode.allow`.
- **Decision.** `auto-mode-owner-acts`.
- **Retire.** Closes when every entry in `autoMode.allow` has a row in the table.
