# The handoff facts file reads a bare repo name's PR as this repo's

- **What.** A handoff line such as `banchi PR #45 is a draft`, with no `owner/repo` pair or URL, makes the facts file print this repo's `#45`. The audit can then apply it to the other repo's line.
- **Where.** `hooks/handoff_facts.py`, the `#N` ids it takes from the handoff.
- **Decision.** `precompact-handoff`, item 24 (the facts file).
- **Retire.** Read a bare repo name as `names_a_repo` in `hooks/reread_check.py` does, and add a case in `hooks/test_precompact_handoff.py` where that line prints UNKNOWN. The file passes.

Seen: 2026-12-30 x1
