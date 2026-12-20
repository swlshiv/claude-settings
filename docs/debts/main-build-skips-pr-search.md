# A session can build with no search of open pull requests

- **What.** On 2026-12-19 a session changed the guard beat step's cap with no search of open pull requests. Draft pull request 4854 was already open: its title says it removes every time cap, and it adds `bin/hang-shell`. The session also told the owner that code had no shared hang helper, from a read of main alone. The prior-work guard covers a builder or test-author brief, not a change the session builds itself. Run afterwards with the task's own words, `bin/item-search --prior-work` did not show 4854 either: it matches words, not the files an open pull request changes.
- **Where.** `hooks/guard_search_claim.py`: the prior-work searches it asks for.
- **Decision.** `check-before-add` (search once before you build a second).
- **Retire.** A first commit on a new branch by a session that has read no open pull request for the files it changes is refused, and a guard case holds it.

Seen: 2026-12-19 x1
