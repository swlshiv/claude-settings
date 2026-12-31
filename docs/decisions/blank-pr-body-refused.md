# A pull request body is never blanked

## The ruling

Question: may a session send an empty body, or a lone placeholder, to a pull request? Answer: no. Guard rule `pr-body-empty-edit-guard` refuses the call (roadmap step `pr-body-placeholder-check`).

- The body is blank when, with its surrounding spaces cut, it is empty or is the one word `placeholder` in any case (hooks/guard_merge.py `_blank_body`). The word inside a longer body is no placeholder.
- Judged: `gh pr create` and `gh pr edit`, in every form of the body flags that hooks/guard_cite.py `message_sources` reads, and a `sh -c` script that holds one. The last value wins. A call with no body flag passes.
- Judged: the `body` field of `mcp__github__create_pull_request` and `mcp__github__update_pull_request`. A call with no `body` field passes.
- A body file is read. It passes in three cases. The file cannot be read. The folder the shell is in cannot be told and the name is relative. An earlier segment of the same call names the file, because that segment may write it.
- It judges in every repo, with or without the merge tool.
- An override lifts it (decision `owner-override`).

## Incident, risk and cost

Mistake: a session sends the lone word `PLACEHOLDER`, or nothing, as the whole body. Incident: a lane sent `PLACEHOLDER` as the whole body of pull request #1969 and restored it within a minute (08:23 CST Nov 8). Harm: the lines that the merge tool and CI read from the body are lost, such as `Drops-lines:` and the session link. Risk kind: named incident, one.

Cost: a substring test per shell call, not pinned. A call whose text holds `gh` and `pr` is split and tokenized, not pinned. A call with a body file reads at most 64 KiB of that one file, not pinned. An MCP create or update call tests its body string, not pinned. No process, timer or file written. A refusal appends one line to the guard log, which `lint/guard_log_report.py` reads, not pinned.

## Unguarded

- A body from standard input (`--body-file -`), a variable or a command substitution.
- A `gh api` write of the `body` field, on a computer or in the cloud. Only a cloud session's `gh api` create of a pull request reads it (decision `gh-write-cloud`).
- A body far shorter than the live body, which the roadmap step also names.
- A placeholder other than the one word, such as `TODO`.

Kind: build
Plan: docs/decisions/blank-pr-body-refused.md#the-ruling (all)
Home: hooks/guard_merge.py
