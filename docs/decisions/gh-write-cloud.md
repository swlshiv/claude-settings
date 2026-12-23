# A cloud session writes to GitHub with gh only to open a draft pull request

## The ruling

Question: which `gh` writes may a cloud session make? Ruling: one, a REST call that opens a draft pull request. Owner, 2026-12-23 00:51 CST, page item 1283, on whether a cloud session may open its own draft pull request with `gh`: "yes of course it can". The bounds below are the lane's.

- The allowed form: `gh api repos/<owner>/<repo>/pulls` as a POST, with `draft` true as a typed field (`-F draft=true`), or with `--input` a JSON file whose `draft` is `true`. `gh pr create` stays refused: the cloud proxy answers it with a 403, because it uses GraphQL.
- The body passes the same checks as a pull request opened by the GitHub MCP tool: it is not blank (decision `blank-pr-body-refused`) and it names the session (decision `pr-create-session-link`).
- A create is judged on the words as the command holds them. The endpoint, the method, the field names, the `draft` value, the body value, the body file path and the `--input` path are written out. A variable or a substitution there is refused, even one the same call sets. `title`, `head` and `base` may hold one, inside double quotes.
- A file that another command in the same call names is refused too. It passes when the guard knows that command as a reader.
- Also refused: stdin, a file path that starts with `~`, and a relative file path where the guard cannot tell the folder, as after a `cd` that may not run.
- Every other write stays refused: `gh pr` and `gh issue` writes, and `gh api` with a write method or a field on any other route. A read passes. A local session keeps `gh`.
- The refusal of a create names the allowed form, with its exact flags. The refusal of any other write names the GitHub MCP tools, and for a session without them it names a session on the owner's computer.
- An override lifts it (decision `owner-override`).

## Why the rest is refused

A `gh` write skips the GitHub MCP tools' footer and the merge tool's checks (PR #2444). A draft starts no full CI run and merges nothing, so opening one skips no check that a later step does not make.

## Incident

2026-12-22 23:05 CST: a cloud session on banchi built and pushed three branches. It had no GitHub MCP tool, and the guard refused `gh api`, so a session on the owner's computer opened its three pull requests. A cloud session on claude-settings reported the same on 2026-12-23. Why the tool was absent is unknown. Its other uses, the ready mark and the merge, have no `gh` route here.

## The cost

No process and no network. Each cloud shell call splits the command and each of its substitutions once. A call whose create names a relative file also walks the folders once. A create reads its body file or input file once for each segment judged. A refusal appends one line to the guard log, as before.

Kind: build
Plan: docs/decisions/gh-write-cloud.md#the-ruling (all)
Home: hooks/guard_merge.py
