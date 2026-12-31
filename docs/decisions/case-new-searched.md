# A Case trailer that says no case covers a behaviour needs a test-folder search first

Applies to: a Bash `git commit` whose message (a `-m` value or a heredoc body) holds a `Case: new: none covers <behaviour>` line (the Case trailer).

## What it does

Guard `case-new-searched` refuses (deny) such a commit. It lets the commit through when this session's transcript holds a `bin/item-search` (`--in <path>`) over a test folder, and the search's words share a word root with `<behaviour>`. A store counts as a test folder when the search's printed stores line names one (`is_test_rel`), or when a printed hit line from inside that store is a test path. When the tool caps its printed hit lines (`SHOWN_MAX` in `lint/search_claims.py`), and a search has hits, `_tree_holds` also lists the file names of each of its stores from the repo tree. The listing stops at the first test file. A search with no hits names no test path, so a mixed folder it searched stays refused. An agent this session spawned counts too, and so does an agent a Workflow call started (`hooks/own_session.py` `agent_transcripts`).

- The refusal function is `case_new_hit` in `hooks/guard_search_claim.py`.
- The words-share-a-root test is `covers_store` in `lint/search_claims.py`.
- The message is read by `commit_messages` in `hooks/guard_merge.py`.
- The line's form is `CASE_NEW` in `lint/check_red_run.py`. Its group 1 is the behaviour.

The refusal names the search to run, and lists each behaviour the commit names. The guard never judges whether the case is new. A truly new case passes with its search.

The session's own searches are read first. The agents' transcripts are read only when the session's own searches leave the claim unbacked.

The capture of the behaviour is pinned by `CaseNewCaptureCase` in `lint/test_check_red_run.py`. The refusal and the pass cases are pinned in `tests/guard/s43889-case-new-searched.py`.

## What it proves and cannot prove

It proves that a related search of a test folder ran before the commit. The search ran in this session or in an agent it spawned. One of its stores is a test folder, as set out under What it does, and its words share a root with the behaviour the commit names.

It cannot prove that no case covers the behaviour. The guard reads the search's command, its printed stores line and the paths of its printed hit lines. For a capped search with hits, it also lists the file names in the repo tree. It opens no file and does not read the text of the hits. It does not judge what the cases cover.

A ritual search passes. One search of a test folder with one shared word passes, whatever it prints.

This is a text proxy for the search that decision `test-practices` P12 asks for before a new case.

## Limits

- The message comes from the `-m` values. It also comes from a heredoc body given as `-F -` or inside `$(cat <<'EOF' ...)`.
- A message from `-F <file>`, `-C`, `-c`, `-t`, `--fixup` or `--squash`, from an editor (no `-m`), or from a `-m` with `$` or a backtick and no heredoc body passes unread. It passes with no stderr line.
- Commits made with the PowerShell tool are unconfirmed to reach the guard.
- A claim whose words are all stop words is always refused. No search can share a root with it.
- No transcript lets the commit through, with one stderr line. A failed transcript read also passes, with a stderr line.
- Earlier commits in a push are not read. CI is not read. Only the commit in the current call is judged.
- The tree listing for a capped search starts at the repo that holds the call's `cwd`: the folder with `.git` at or above it, or the `cwd` itself when there is none. That can differ from the checkout the search ran in. A `cwd` that is not an absolute path lists no tree.
- A capped search with hits counts when its store's tree holds any test file, even when no printed hit is a test path. So a capped search of `.`, with one shared word, passes in a repo that has test files.
- The sibling check `suite_none_backed`, which checks Prior-work claims, still reads only the bare stores label. It reads no hit path and no tree.
- A search of a mixed folder is refused when its printed hit lines name no test file and the tool did not cap them, even for an honest search; search the test folder itself instead.

## Cost

No new process, file, log or timer. The case-new check runs at most one regex when the call has no `case: new` text (`CASE_CUE`, in the guard's search-claim hook).

- A commit with the line reads the session transcript at most once.
- A `Case: extended` commit reads no transcript.
- `cns_bound_check`, a check in the guard's case-new test file, pins at most one open of the transcript.
- `cns_extended_check` in the same file pins zero opens for a `Case: extended` commit.
- `cns_control_check` in the same file shows the probe sees the read at all.
- A capped search with hits may list file names in the repo tree. For each claimed behaviour, each store the printed lines do not settle is listed until a test file is found. A listing with no test file covers its whole store, pruned folders excepted (`.git`, `node_modules`). No file is opened. The check runs again over the agents' searches when the session's own searches leave the claim unbacked.

The file-name listings and the agents' transcripts are outside those counts. Their cost is unmeasured.

## Measure of use

Probes, run at origin/main 5c8d60de20:

- `git log origin/main --format=%B | grep -c '^Case: new'`: 437 lines.
- `git log origin/main --extended-regexp --grep='^Case: new' --format=%h | wc -l`: 206 commits.

The probes match the `Case: new` prefix. That is wider than the guard's form, `Case: new: none covers`. They count commits in history, not refusals. The refusals and false alarms of this rule are unmeasured.

## Basis

The owner's words, typed 17:59 CST, Dec 6, 2026, in the Mac test-authoring lane's chat (session local_82922da2), quoted word for word: "this is a stale rule that was enforced far too literally when in reality it started superceding my own requests". Relayed to Windows by the Mac lane, mail 57afeeb38447.

Basis under rule `building-guard-needs-mistake-or-grant`. That rule says a guard the owner asks for needs no incident, and his words count whether typed or relayed (decision `session-tiers`, owner 10:41 CST Nov 25). It says a paraphrase, or a guard a session proposes that he has not granted, still needs a mistake Claude has made or is likely to make. His 17:59 CST ask above is quoted word for word, so it counts.

Mistake and harm, named here so the record meets the rule either way: a test-author writes `Case: new` for a behaviour that an existing case covers, without the search P12 asks for. The harm is two cases that pin one behaviour. Guards stop mistakes, not an attacker (decision `guard-guards-mistakes-only`).

## Picks (lane's, not owner rulings)

The owner's words above cover that the guard exists. They do not set its shape. These readings are the lane's picks:

- Pick (lane's): the refusal is a deny, in the `shell_hit` family, through `case_new_hit`.
- Pick (lane's): the words-share-a-root test in `covers_store`. A search's words must share a word root with the behaviour's words.
- Pick (lane's): the window. The search runs in this session, or in an agent it spawned when the session's own searches leave the claim unbacked.
- Pick (lane's): the test-folder test, as set out under What it does. The path check is `guard_paths.is_test_rel`, applied to each stores label, hit path and tree file. A search over the decision stores alone does not count.
- Pick (lane's): the refusal text, which names the search to run.

Kind: process
Home: hooks/guard_search_claim.py
