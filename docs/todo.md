# Todo

Open work lives in roadmap steps, filed through triage. The old items are archived on branch `archive/todo-md`.

- Fix install.sh linked-worktree check: false comment at install.sh:183, git errors read as not linked (:185-186), missing refusal tests (GIT_DIR, spaces, symlink, no-.git subfolder). Lane install-wt-check-gaps. Owner, 14:27 CST Dec 18: fix then?
- Each caller PR of the shared record-branch reads derives its record-branch constant; a later PR takes `check_runner_state.py` `HOME` and `stale_pages.py` `RECORD_REF`. Lane search-claims-one-reader. Owner grant, 11:03 CST Dec 19.
