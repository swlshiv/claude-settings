# A cloud session opens a pull request with `gh api` only as a draft

## The ruling

Question: what does a cloud session owe for a `gh` write that a computer does not? Ruling: nothing but what a computer already requires of a new pull request: it opens as a draft, names its session, and has a description. Every other `gh` write meets the same rules as on a computer.

The owner, 2026-12-23 CST, relayed by the step's Mac session:

- 23:12: "I don't see why cloud should be any different from however local is, so keep them uniform (verify first)".
- 23:22: "gotcha so why do we sttrong arm cloud if the same gap exists in local? i'm not a fan of that".
- 23:27: "agreed/approved !", to this text: "The cloud keeps only what your computer already requires of a new pull request: it opens as a draft, names its session, and has a description. The raw merge gap gets written down as a note for both sides, with no new guard."
- 00:51, page item 1283, on whether a cloud session may open its own draft pull request with `gh`: "yes of course it can".

What this rule judges, and the bounds, which are the lane's:

- Judged: a `gh api` POST to a pulls route, in a cloud session only. A local session skips the rule.
- A pulls route is `repos/<owner>/<repo>/pulls`, also with a query, as an `api.github.com` URL, or with a variable or a substitution in the path between `repos/` and `/pulls`. The allowed form takes only the plain route, so each other form is refused. A route whose `repos/` part comes from a variable, such as `"$BASE/pulls"`, passes.
- The allowed form: `draft` true as a typed field (`-F draft=true`), or `--input` a JSON file whose `draft` is `true`.
- The body passes the same checks as a pull request opened by the GitHub MCP tool: it is not blank (decision `blank-pr-body-refused`) and it names the session (decision `pr-create-session-link`).
- A create is judged on the words as the command holds them. The endpoint, the method, the field names, the `draft` value, the body value, the body file path and the `--input` path are written out. A variable or a substitution there is refused, even one the same call sets. `title`, `head` and `base` may hold one, inside double quotes.
- A file that another command in the same call names is refused too. It passes when the guard knows that command as a reader.
- Also refused: stdin, a file path that starts with `~`, and a relative file path where the guard cannot tell the folder, as after a `cd` that may not run.
- A route that is wholly one variable, such as `"$URL"`, is a create when the call carries both a `head` and a `base` field. Without both it passes. A route that is wholly a substitution passes, and so does a whole-variable route whose `head` and `base` stand in an `--input` file.
- The refusal names the allowed form, with its exact flags.
- An override lifts it (decision `owner-override`).

## What passes, and why

Every other `gh` write passes this rule: `gh pr` and `gh issue` writes, and `gh api` with a write method or a field on any other route. A computer may run the same command, so the cloud is held to the same rules and no others, such as `merge-checks`, `draft-pr`, `pr-body-empty-edit-guard`, `ready-mcp-mark-guard` and `pr-create-session-link`. No check is added for a raw merge, a ready mark or a queue join by `gh api`. No guard on either side reads a raw `gh api` merge (note `raw-gh-api-merge-unguarded`). The cloud proxy answers GraphQL, and so `gh pr` and `gh issue`, with a 403. A cloud session writes by REST, as with `gh api`, or by the GitHub MCP tools.

## Incident

2026-12-22 23:05 CST: a cloud session on banchi built and pushed three branches. It had no GitHub MCP tool, and the guard refused `gh api`, so a session on the owner's computer opened its three pull requests. A cloud session on claude-settings reported the same on 2026-12-23. Why the tool was absent is unknown.

## The cost

No process and no network. Each cloud shell call splits the command and each of its substitutions once. A call whose create names a relative file also walks the folders once. A create reads its body file or input file once for each segment judged. A refusal appends one line to the guard log, as before.

Kind: build
Plan: docs/decisions/gh-write-cloud.md#the-ruling (all)
Home: hooks/guard_merge.py
