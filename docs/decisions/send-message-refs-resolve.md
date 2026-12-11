# A message to another session names only refs that exist

## The ruling

A send to another session is refused when its text names a commit, a pull request or a PR comment of this repo that does not exist. The refusal names each missing ref. The guard stops a mistake Claude makes, not an attacker (`guard-guards-mistakes-only`).

Kind: build
Plan: docs/decisions/send-message-refs-resolve.md#the-ruling (all)
Home: hooks/guard_message_refs.py

**Incident.** 2026-11-08, lane `notes-fix-large-1` sent batch runner 8 a record link it typed before the post returned. **Harm stopped:** a session acts on a ref that does not exist.

**Ruling.** Coordinator, 2026-11-08 02:30 CST: reuse the sha function of decision `agent-report-shas-resolve` on the send tools. Name the repo each ref resolves against, and state the cost of each GitHub read.

## What is judged

Rule `message-ref-missing`, in `hooks/guard_message_refs.py` (`hit` for the three send tools, `shell_hit` for a Bash or PowerShell `mail send`).

- **Sends.** `SendMessage`, `mcp__claude-code-remote__send_message`, `mcp__ccd_session_mgmt__send_message`, and a shell `mail send`. The text is read only through `hooks/send_text.py` `send_texts`, the one reader of what a call sends. For `mail send` that is the heredoc, here-string, piped echo or `--body-file` body, never the `--to` address. `create_session` is outside the rule: its prompt starts a lane.
- **Main session only.** A call whose payload holds an `agent_id` is not judged, so an agent's `SendMessage` or `mail send` passes. The old build judged the main session's `send_message` only, and rule `agent-no-remote-tools` refuses an agent's remote tools first. A payload with no `cwd` is not judged.
- **Commit sha.** A run of 7 to 12, or exactly 40, lowercase hex characters with a digit and a letter a-f, that touches none of `- _ / # @ =` and no period except in a range or before a sentence mark. A `github.com/<owner>/<repo>/commit/<sha>` URL of this repo is judged too. A hex run right after the word `mail`, `session`, `id`, `Re` or `reply to` (any case, with `#`, `:` or a backtick between) is a mail or session id and is skipped, per run, never per line. The token rule lives in `hooks/guard_message_refs.py` until the hand-back layer of decision `agent-report-shas-resolve` is built; it then takes the one home.
- **Pull request.** `PR #N`, `PR N`, `PR: #N`, `PR (#N)`, `**PR** #N`, `` PR `#N` ``, `PR number N`, `pull request #N` and `#N (PR)`, in any case. `PR: #N` and `PR (#N)` need the `#`, so `PR: 2500 lines` is no PR. Every number of a list counts (`PRs 7 and 8`, `PRs #7, #8 and #9`, `PRs #7 #8`, `PRs #7 or #8`, `PRs #7 + #8`). After a singular `PR`, a further number needs its own `#`, so `PR #7, 12 files` names one PR. A bare `#N` with no `PR` word is skipped: it may be an issue or an item. A `PR` or `pull` word with other words or marks before its `#N` is judged too (`PR is #N`, `PR opened: #N`, `PR [#N]`, `pull #N`). The gap holds no digit, `#`, `.`, `;`, `!` or `?`, at most 6 words and at most 200 characters, no issue word and no closing verb (`closes`, `closed`, `closing`, `fixes`, `fixed`, `fixing`, `resolves`, `resolved`, `resolving`). A second PR word ends the gap. A `github.com/<owner>/<repo>/pull/N` URL of this repo, with or without a scheme and with any tail such as `/files`, and this repo's own `owner/repo#N` count too, unless an issue word or a closing verb comes just before the `owner/repo#N`. A merged or closed PR keeps its `refs/pull/N/head`, so it passes.
- **PR comment.** A `github.com/<owner>/<repo>/(pull|issues)/N#issuecomment-<id>` URL of this repo.

## Which repo

"This repo" is the `owner/repo` of the checkout's `origin`, read raw from `.git/config` by `mail.repo_parts` (`hooks/mail.py`), so an `insteadOf` rewrite is not applied. Text that names another repo is skipped:

- A URL to another repo, and a PR number or sha in that URL's link text.
- A sha, PR number or comment link on a `> ` quoted line or inside a double-quoted span that closes on its line: quoted text may come from another repo.
- A sha or PR number on a line that names another repo. A line names another repo when it holds an `owner/repo` that is not this repo, marked or not: a ref on that line is that repo's. A `#` or `@` right after it counts for any owner and name. With any other mark (`:`, the word `PR`) or none, it counts only for a lowercase owner and name, neither all digits, so `CI/CD:`, `Done/Next:` and `2/3:` are labels. With no mark at all, it is also no repo when its first segment is a top-level name of the checkout (`bin/merge` is a path; the root listing is read once per send, and an unreadable listing counts as no path) or when it is a common English pair (`COMMON_PAIRS` in `hooks/guard_message_refs.py`: `and/or`, `either/or`, `w/o`, `n/a`, `y/n`, `pass/fail`, `client/server`, `test/lint`, `bash/sh`, `main/stable`, `read/write`, `input/output`, `yes/no`, `on/off`, `true/false`). `origin/`, `upstream/` and this repo's branch prefixes (`BRANCH_PREFIXES` in `hooks/shared_names.py`) never count, nor does a name that ends in a file extension. A line that names this repo, or no repo, still judges its refs.

With no origin, only shas are judged, and each PR or comment link is named as unchecked. In a folder that is in no git repo, a PR or comment link is not judged and not named.

## Fail open

- Only a clear answer refuses: a commit that `git cat-file` reports missing in a full clone, no `refs/pull/N/head` in a good `git ls-remote`, or `gh api` exiting non-zero with `HTTP 404` on stderr. Any other failure leaves the ref unchecked.
- A shallow clone with a missing sha, a folder that is no git repo, a git call that fails or times out: each sha is named as unchecked, and the send is allowed.
- `ls-remote` or `gh` fails, times out (5 s each) or is missing: allowed, each such ref named as unchecked.
- At most 5 comment links, 20 PRs and 20 shas are read per send. The rest are named as unchecked.
- The names go in one `additionalContext` line that `main()` in `hooks/guard.py` prints through `print_note`, so the sender reads it in the tool result. It holds no `permissionDecision`, since an explicit allow would skip the permission prompt. It prints only when the call is allowed; a refusal, from this rule or a later one, prints its own reason. It carries no git or gh error text. An allowed send writes no log line.
- An owner override lifts the refusal (decision `owner-override`).

## Cost

A send with no sha, no PR number, no `owner/repo#N` and no `github.com` link starts no process. The origin is a file read, never a process. Per send, at most 8 reads start: one `git cat-file --batch-check` for all shas, one `git rev-parse --is-shallow-repository` only when a sha is missing, one `git ls-remote origin` for all PR numbers, and up to 5 `gh api` reads, one per comment link. Each read stops at 5 s, so a send waits at most 40 s, well inside the PreToolUse hook timeout of 600 s (limits row `command-hook-timeout`). The `ls-remote` and `gh` reads are network reads and their time is unmeasured. A line-scan time is bounded by the 200-character gap cap and unmeasured on this build. The guard log gets a line only for a refusal. The check writes no file and starts no timer or long-lived process.

## Known gaps

The parser limits of the PR and sha forms are in note `message-ref-limits`. Other gaps:

- An issue number, a branch name and a record path are not judged.
- A line that names another repo skips every ref on it, so a made-up ref of this repo on that line passes. An unmarked lowercase `a/b` whose first segment is no top-level name of the checkout and not a common English pair (`docs-old/guard`, a branch with another prefix) reads as another repo.
- Numbered items within six words of a PR word are judged even when they name a step or an issue (note `message-ref-list-items`).
- A fork's `origin` lacks the upstream's `refs/pull`, so a PR of the upstream reads as missing. The owner's repos are not worked from forks.
- A ref that exists but is the wrong one passes.
- A sha resolves only in the local clone. A commit pushed from another clone and not yet fetched reads as missing, and the send is refused. The refusal says to `git fetch origin`.
- A scheduled send, `send_later`, is not judged.
- A call from an agent is not judged (see What is judged).
- The hand-back layer, an agent's report naming a missing sha (decision `agent-report-shas-resolve`), is not part of this rule.
