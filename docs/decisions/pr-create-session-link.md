# Every pull request names its session in the body

## The ruling

Question: may a session open a pull request whose body does not name that session? Ruling: no, for a session with a known id, in any repo and any folder. Guard rule `pr-create-session-link` refuses the create and prints the line to add (roadmap step `pr-create-session-link`). The owner, typed 20:48 CST Dec 13, 2026: "agreed -- idk how enforceable it can be it'd need a refuter btu then yea agreed". He agreed to this proposal, which is not in his words: "Stamp every pull request. Gain: each one names its session, visible from any machine. Lose: a session that only pushes or comments is not named on it." A refuter ran before the build.

- The line. A cloud session: `Session: https://claude.ai/code/session_<x>`; the link counts anywhere in the body. A desktop session: `Session: local_<uuid>`, on a line of its own; a `claude.ai/code/local_` URL does not count.
- The id. The cloud id first (`remote_session_id` in `hooks/override.py`), else `CLAUDE_CODE_HOST_SESSION_ID` when it has the local id shape. A host id of another shape is no id, and the create passes.
- One reader: `own_session_link` in `hooks/own_session.py`, beside the id shapes. The guard and the merge tool both ask it. The merge tool refuses a standing session's cloud confirm of a draft, and a take-out, for a body that does not name that session (`standing_draft_refusal`, `take_out_refusal`).
- Judged: the GitHub MCP create tool, from a cloud or a desktop session. A shell `gh pr create` (Bash or PowerShell), from a desktop session. A cloud session's is refused by rule `gh-write-cloud`, which asks the same line of the `gh api` draft create it allows (decision `gh-write-cloud`).
- A shell body is read from `-b`, `--body`, `-F`, `--body-file` and a heredoc. A body the guard cannot read holds no line: `--fill`, `--web`, `--template`, a stdin pipe, a shell variable, or a body file that the same call writes.
- The refusal gives the exact line to add. It names no tool or flag it refuses (rule `git-remedy-never-names-target`).
- An override lifts it (decision `owner-override`).

## Not enforced

- A pull request opened on the web page.
- One opened through `gh api` from a desktop session, through GraphQL or `curl`, or by the `gh pr new` alias.
- A `gh pr create` inside a script file.
- A later edit of the body that drops the line.
- A session that only pushes to or comments on a pull request.
- Whether every guard process sees the host id is unmeasured. A guard with no id passes the create.

## Incident, risk and cost

Mistake: an agent opens a pull request and leaves the line out. Harm: the pull request does not name its session, so no one on another machine can find the session that opened it, and a standing session's cloud confirm of a draft is refused late, after review and CI, until the body is edited. The check moves that refusal to creation, where the fix costs one retry. Risk kind: named incident, count not measured.

Cost: no `gh` call, and no merge tool load. A create by MCP reads two env variables. A shell call from a desktop session that holds the word `create` is parsed once more, and a create reads its body file. None of these is pinned. A refusal appends one line to the guard log, which `lint/guard_log_report.py` reads, not pinned. No process outlives the call.

Kind: build
Plan: docs/decisions/pr-create-session-link.md#the-ruling (all)
Home: hooks/guard_merge.py
