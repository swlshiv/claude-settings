# The merge tool's title line gives a role session the work-title form

- **What.** A session that holds a role and merges a pull request is asked for `<code> [<repo>] <Kind>: <same words>`, but a role title has no words. The rename check allows any change from a role title, so the role's name can be replaced.
- **Where.** `merge/merge.py` `say_title_line`, which gives `title_status.reminder` no old title.
- **Decision.** `session-title-status` (the session title codes).
- **Retire.** The `mq` and `fin` lines tell a role session to keep its role's name, shown by a case in `merge/test_merge.py`.
