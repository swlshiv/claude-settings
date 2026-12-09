# A Case trailer that says no case covers a behaviour needs a test-folder search first

Applies to: a Bash `git commit` whose `-m` message holds a `Case: new: none covers <behaviour>` line (the Case trailer).

## What it does

Guard `case-new-searched` refuses (deny) such a commit. It lets the commit through when this session's transcript holds a `bin/item-search` over a test folder (`--in <test folder>`), or over a folder such as `lint` or `.` whose printed hit lines name a test file (when the tool capped its hit lines, whose tree holds one), and whose words share a word root with `<behaviour>`. An agent this session spawned counts too.

- The refusal function is `case_new_hit` in `hooks/guard_search_claim.py`.
- The words-share-a-root test is `covers_store` in `lint/search_claims.py`.
- The message is read by `commit_messages` in `hooks/guard_merge.py`.
- The line's form is `CASE_NEW` in `lint/check_red_run.py`. Its group 1 is the behaviour.

The refusal names the search to run, and lists each behaviour the commit names. The guard never judges whether the case is new. A truly new case passes with its search.

The session's own searches are read first. The agents' transcripts are read only when the session's own searches leave the claim unbacked.

The capture of the behaviour is pinned by `CaseNewCaptureCase` in `lint/test_check_red_run.py`. The refusal and the pass cases are pinned in `tests/guard/s43889-case-new-searched.py`.

## What it proves and cannot prove

It proves that a related search of a test folder ran before the commit. The search ran in this session or in an agent it spawned. Its printed stores line names a test folder, or a folder whose printed hit lines name a test file (read from the tree when the tool capped its hit lines); a zero-hit search of a mixed folder names none. Its words share a root with the behaviour the commit names.

It cannot prove that no case covers the behaviour. The guard reads the search's command and its printed stores line. It does not read the cases the search found, and it does not judge what they cover.

A ritual search passes. One search of a test folder with one shared word passes, whatever it prints.

This is a text proxy for the search that decision `test-practices` P12 asks for before a new case.

## Limits

- The message comes from the `-m` values. It also comes from a heredoc body given as `-F -` or inside `$(cat <<'EOF' ...)`.
- A message from `-F <file>`, `-C`, `-c`, `-t`, `--fixup` or `--squash`, from an editor (no `-m`), or from a `-m` with `$` or a backtick and no heredoc body passes unread. It passes with no stderr line.
- Commits made with the PowerShell tool are unconfirmed to reach the guard.
- A claim whose words are all stop words is always refused. No search can share a root with it.
- No transcript lets the commit through, with one stderr line. A failed transcript read also passes, with a stderr line.
- Earlier commits in a push are not read. CI is not read. Only the commit in the current call is judged.

## Cost

No new process, file, log or timer. The guard stops at one regex when the call has no `case: new` text (`CASE_CUE` in `hooks/guard_search_claim.py`).

- A commit with the line reads the session transcript at most once.
- A `Case: extended` commit reads no transcript.
- `cns_bound_check` in `tests/guard/s43889-case-new-searched.py` pins at most one open of the transcript.
- `cns_extended_check` in the same file pins zero opens for a `Case: extended` commit.
- `cns_control_check` in the same file shows the probe sees the read at all.

The agents' transcripts are outside those counts. Their read cost is unmeasured.

## Measure of use

Probes, run at origin/main 5c8d60de20:

- `git log origin/main --format=%B | grep -c '^Case: new'`: 437 lines.
- `git log origin/main --extended-regexp --grep='^Case: new' --format=%h | wc -l`: 206 commits.

The probes match the `Case: new` prefix. That is wider than the guard's form, `Case: new: none covers`. They count commits in history, not refusals. The refusals and false alarms of this rule are unmeasured.

## Basis

The owner's words, typed 17:59 CST, Dec 6, 2026, in the Mac test-authoring lane's chat (session local_82922da2), quoted word for word: "this is a stale rule that was enforced far too literally when in reality it started superceding my own requests". Relayed to Windows by the Mac lane, mail 57afeeb38447.

Basis under rule `building-guard-needs-incident` as of 9bc7b960e6. That rule says a guard the owner asks for in his own typed words needs no incident. It says a relayed ask, or a guard a session proposes itself, still needs an incident.

Mistake and harm, named here so the record meets the rule either way: a test-author writes `Case: new` for a behaviour that an existing case covers, without the search P12 asks for. The harm is two cases that pin one behaviour. Guards stop mistakes, not an attacker (decision `guard-guards-mistakes-only`).

## Picks (lane's, not owner rulings)

The owner's words above cover that the guard exists. They do not set its shape. These readings are the lane's picks:

- Pick (lane's): the refusal is a deny, in the `shell_hit` family, through `case_new_hit`.
- Pick (lane's): the words-share-a-root test in `covers_store`. A search's words must share a word root with the behaviour's words.
- Pick (lane's): the window. The search runs in this session, or in an agent it spawned when the session's own searches leave the claim unbacked.
- Pick (lane's): the test-folder test. The printed stores line names a test folder (`guard_paths.is_test_rel`). A search over the decision stores alone does not count.
- Pick (lane's): the refusal text, which names the search to run.

Kind: process
Home: hooks/guard_search_claim.py
