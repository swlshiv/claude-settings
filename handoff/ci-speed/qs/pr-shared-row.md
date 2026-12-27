The strict check may excuse a file that picks more than half of a repo's tests, by a named row with the owner's grant. It read such a row as out of date as soon as none of the newest 20 changes touched the file. Then it failed with "passes, so delete the row", although the file still picked over half. The other way round, a file of the row that fell under half was never named.

- **The row is judged by its own files.** `pick_check.py --also <path>` picks a path whether or not a recent change touched it. The strict check passes the row's paths, and only for a repo that has such a row.
- **In use:** one line says which file keeps the row and that no recent change touched it.
- **A file that fell under half, or is gone,** is a miss that names it: take it out of the row. The row goes only when none of its files is wide.
- **A file that no rule names a test for** says so. It does not read as "picks 0".
- **A row with another grade** than the one that this line has is refused.

Without `--also` the pick check prints what it printed before.

**Tried on degen** (read only): `server/api.py` 213 of 319, `server/db.py` 222 and `server/media.py` 218 read wide, `server/models.py` 124 reads narrow. The added time is lost in the noise of a loaded machine (516 s with it, 579 s without).

The `Red-run:` and `Case:` lines of the new and extended cases stand in the two test commits, 0c009d45b7 and ca96af3caa.

Rules checked: strict-run — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
