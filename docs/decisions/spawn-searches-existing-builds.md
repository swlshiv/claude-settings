# A build spawn names the prior work it searched

## The ruling

Rule `spawn-searches-existing-builds` in `hooks/guard.py` refuses a build spawn whose brief has no `Prior work:` line that names something, or whose none rests on no search. The line reader and the lane forms are `prior_work_lines`, `_prior_work_verdict` and `prior_work_lane_hit` in `hooks/guard_merge.py`. The Agent form is `prior_work_agent_hit` in `hooks/guard_merge.py`, called from `judge` in `hooks/guard.py` after `brief_claim_hit`. The none check is `none_claim`, `none_backed` and `suite_none_backed` in `lint/search_claims.py`.

- Read three calls. First, an Agent or Task call to a builder or a test-author (its prompt; the roles are `BRIEF_CLAIM_ROLES`). Second, a `create_session` that tags a lane (its prompt). Third, a `send_message` whose first non-blank line after any Grant line starts `Lane brief:` (its message). Scope (owner's ruling, 21:54 CST Dec 5, 2026, typed in the Sim Manager's chat and relayed by the Sim Manager, not typed to this session; the ruling is quoted with one term changed to the glossary term: the owner's "fix check" is written here as "fix verifier"; waiting-page item 921, pick a, answered "approved"): "check every spawn that makes something. Readers make nothing, so they are exempt: reviewer, fix verifier, Explore, refuter and design reviewer." The record lists the makers checked as: builder, test-author, record-writer, designer and lane. The Plan agent and the advisor are on neither list; whether they are readers is open (waiting-page item 996, recommended: readers). The guard reads only the three calls above, so a record-writer or designer spawn passes until step `prior-work-maker-spawns` lands.
- The line: `Prior work: <text>`, on a line of its own, after optional markdown lead characters. The marker matches without case. The colon may sit outside bold (`**Prior work**: x`), and a numbered-list lead (`1. `) is allowed. A line inside a code fence does not count. Each call is judged by its own text, so an earlier spawn's line grants nothing. A `<placeholder>` is cut first. A parenthesised group after a word is cut next, as a qualifier: it names nothing, so `n/a (new area)` reads as `n/a`. A group with no word before it, such as `(#3560)`, names something. The rest is split on `|`, `,` and `;`, and each piece is judged:
  - Empty: every piece is nothing, `n/a` or `na`, a dash (`-`, an en dash or an em dash), `tbd`, `tba`, `todo` or `?`. A bare `Prior work:` is empty. Refused.
  - None: the text starts with `none found`, or is a bare `none` (`none.` and `none!` count too). A none passes only as `none found for <words>`, and only when the none check below backs it. The words end at a parenthesis or an em dash. A bare `none found`, or `none found for` followed by nothing or only stop words, is refused on its text alone.
  - Named: anything else, such as `#N (state) | <branch>`, a path, a slug or a commit. It passes with no read. Nothing is resolved, and no git starts.
- Verdict: a call passes when any of its Prior work lines is named. Otherwise it passes when any none line is backed. Otherwise it is refused. The refusal says either that no line names anything, or that a none rests on no search.
- The none check reads the session transcript (the hook's `transcript_path`). The searches in it must back the none. A search counts when its call ran and its result is not an error. A grep that exits 1 counts, since it ran and found nothing.
  - A builder or a lane none needs both halves, for each term. A term is split on `,`, `;`, `|`, ` / `, `and` and `or`. Stop words drop out. Words compare as stems.
  - Pull requests in every state: `gh pr list --state all` (or `-s all`), `gh search prs` with no `--state` or `is:` set to open or closed, `gh api` on `pulls` with `state=all`, or a GitHub MCP call whose name starts `mcp__github__` or `mcp__plugin_github_github__` (the connector's tool names are unverified), holds `pull`, and holds `search` (its text has no `state` or `is:` set to open or closed) or `list` (its text has `"state": "all"`). An open `gh` listing and a closed `gh` listing, each holding the term's words, together count as every state. The words are every word of the command, flags included.
  - Branches or main: `git grep`, `git log -S`, `-G` or `--grep` (any ref), a grep fed by `git show <ref>:<path>`, or a whole listing: `git branch -a` or `-r` with no pattern, `git for-each-ref`, `git ls-remote`. A whole listing holds every word, and its output is not read. A `git branch -a <pattern>` holds the pattern's words. An MCP call never backs this half.
  - A test-author none needs no pull-request or branch search. It needs an item-search (`bin/item-search`) whose last line reads `0 hits`, over a store that is a test path (a folder such as `tests/guard` is one), with its words no wider than the term.
  - The agents' transcripts beside the session's transcript are read only when the session's own searches leave the none unbacked.
- Cost: a brief whose Prior work line names something reads no transcript and starts no process. An empty line or a bare none reads no transcript either. A worded none reads the session transcript once per none line (unmeasured). It reads the agent transcripts beside it only when the session's own searches leave the none unbacked (unmeasured). The check starts no process and writes no file. A check that raises prints a stderr line. The searches a none needs are the session's own calls, run before the spawn, and the check starts none of them.
- Departs from: the owner's 18:18 CST Nov 15, 2026 words set the search and its scope. They say all standing sessions must first see whether what they spawn has already been built somewhere, before starting it again (see `docs/concepts/agents.md`, the ruling at 2026-11-15T18:18). The owner's 21:54 CST Dec 5, 2026 ruling narrows the spawns checked to makers. The owner's words do not name the form of the search (open and closed pull requests, branches and main); the rule sets it. The hook now reads a transcript for that. For a builder or a lane it reads a pull-request search in every state and a branch or main search. For a test-author it reads an item-search of the test suite. A transcript read shows that a search ran. It cannot show that the search found nothing relevant.
- The override lifts it (`owner-override`, the owner's typed override). It is not in `never_lifted`: the owner may mean the spawn as it stands.
- Owner rulings on the line form, from Sim Manager's chat, relayed 15:33 CST Dec 4, 2026:
  - 10:11 CST Dec 4, on option 98c: "this is objectively the right answer but will need the most planning behind it right -- i'd say put it in your open work file".
  - 14:11 CST Dec 4, on 101c: "plan all four now, build one at a time." Answered "approved".
  - 15:33 CST Dec 4, on 103a: "the first PR refuses `n/a` and demands a backed `none found`, with no resolver yet". Answered "ok 103a is fine".
- The resolver, which checks that a cited path, slug or PR exists and resolves it, is not built here. It is the later step `step:cite-resolver-one-home`.

## Known holes

- A named line passes with no check of what it names. `Prior work: nothing found`, `Prior work: searched`, and a PR, branch or slug that does not exist all pass. No resolver is built, by owner choice.
- A free-text negative passes as named, with no search. Examples: `none yet`, `nothing`, `no existing build found`, `none of the above`, `nothing found`, `no PRs`. This is the form most likely to be written by mistake. Owner ruling 103a (15:33 CST Dec 4, 2026) keeps it a hole: it asks only that `n/a` is refused and a `none found` is backed.
- A dash, colon or comma qualifier is not cut, so the line passes as named: `n/a — new area`, `n/a, new area`, `none — checked`, `none: checked`. Only a parenthesised qualifier is cut (see The line).
- The check reads each search's command, not its output. A pull-request listing with no rows, and a grep that exits 1, count toward a none. The transcript shows that a search ran, not what it found.
- A search holds every word of its command. A pull-request listing that names the term in any flag backs it.
- A whole branch listing backs the branch half for every word. The refusal text itself names `git branch -a`, so a session that runs only that command passes the branch half for any none.
- A search of any ref counts for the branch half. A `git grep` of the current worktree counts as a branch or main search.
- Connector names unverified: `MCP_GITHUB_PREFIXES` in `lint/search_claims.py` matches both `mcp__github__*` and the session's own GitHub connector, `mcp__plugin_github_github__*`. Its tool names are unverified. The pull plus list-or-search word check is unchanged.
- An open and closed split of GitHub MCP pull-request listings does not count as every state. Only `gh` listings split that way count.
- A merged-only listing counts toward neither half when it is `gh pr list --state merged`. A `gh search prs` or GitHub MCP search whose text holds `is:merged`, with no open or closed term, counts as every state, so it backs a none on its own.
- A worded none passes when the check cannot read the transcript: no `transcript_path` in the hook payload, a path that is not a file, or any exception in the none check. An exception prints a stderr line that says the check failed open. A hook timeout lets the spawn through in the same way (decision guard-hooks-fail-closed).
- Record-writer and designer spawns pass with no `Prior work:` line. Step `prior-work-maker-spawns` extends the guard's 9e1 check to them.

## Protected by

The `prior-work:` cases in `tests/guard/s40805-role-model.py` (the Agent spawns, the none cases, and the test-author item-search case) and in `tests/guard/s42910-lane-step-pr.py` (the lane starts and briefs).

The concept of prior work has one home: decision `check-before-add`.

Kind: process
Home: hooks/guard_merge.py
