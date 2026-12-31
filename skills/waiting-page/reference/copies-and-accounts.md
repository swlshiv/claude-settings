# Copies and accounts

Read this when the writer keeps the page's copy in the repo, when a repo registers an artifact, or before the Claude account, the org or the machine changes.

On a moved repo, each `ArtifactData`, `ArtifactComments` and `Artifact` step here has its git form, or none, in the table in `SKILL.md` ("On a moved repo: git in place of ArtifactData"). The store is the copy there.

## Keep a copy in the repo

A page that is lost or moved to another org takes its items with it. So the writer keeps a copy of the page's data in the repo (decision
`waiting-data-in-repo`). A record copy holds an ask's file ids and names, not the assets themselves.
The copy lives on the repo's record branch, never on main. Main moves only by pull
request. The record branch (`roadmap` by default, `~/.claude/lint/layout.py` `record_branch()`) takes a direct push.

On a moved repo no export runs: the record branch already holds each store write, one commit per write.

The writer runs this at each wake, as step 3 of "Keep the page on main's code", before any republish. A lane
never runs it. There is one path: the record branch's own worktree. Never write the copy anywhere else.

1. Check out the record branch in its own worktree (`roadmap`; the repo's extras file may name another).
   Name the copy folder: take the path `python3 ~/.claude/lint/layout.py path <repo root> waiting-data` prints,
   and use that path inside the worktree.
2. List each of the six collections, `items`, `answers`, `groups`, `asks`, `meta` and `receipts`, with `db_list` on
   the registered page, `limit` 1000 and `as_file: true`. Pass each `nextCursor` back as `cursor` until it is empty.
   The session that exports runs the lists itself: an agent's results sit in its own transcript. Pass no `asLevel`.
   Pick and type no record.
3. Run `python3 ~/.claude/skills/waiting-page/export_page.py --from-session --out <copy folder> --page <file> --account <label>`.
   The script reads the newest of those lists of each collection from this session's transcript.
   `<label>` is this account's label in the registry's `links`. Without it the export prints the link's label, records
   no sightings and deletes nothing.
   `<file>` is the file saved by this session's newest `mcp__claude-artifacts__read_file` of `paths` `["index.html"]`
   ("Keep the page on main's code" step 1). Its HTML lands in the copy as
   `page/page.html`, written only when it changed. A run without `--page` is refused, because git would keep old page
   code. The script refuses a `<file>` whose sha256 is not the one that read gave, and a read older than a publish of
   the page by this session or an agent of it: read the page again, then export.
   If the page cannot be read, run no export at this wake, and say so in the reply.
   Name a collection that really emptied with `--allow-empty <collection>`. Without it, an emptied
   collection is `unknown`.
   A set that is older than the last commit on the copy folder is refused, unless that commit used it: list again.
   So is a set that is older than a write to the page by this session or an agent of it, or than an agent's list of the
   page: list all six again.
   Only where the script finds no transcript, run `--fetched <folder>` (below) in place of `--from-session`. It prints
   that the copy is unproven. Where it finds a transcript, it refuses `--fetched` for this export.
4. Read the verdict line. The script commits and you push. A run in the worktree commits what is uncommitted in the
   copy folder and no other path, prints `committed <hash>`, and never pushes. A checkout that fails the record branch check, such
   as one behind the branch for this folder, writes and commits nothing (`unknown`). In a checkout that passes it, the copy is
   written and not committed in three cases: the checkout is on a lane branch, it is on a detached HEAD that lacks the
   record branch tip, or the copy folder is the checkout root. `--no-commit` writes the copy and makes no commit.
   - `same`: stop. There is nothing to push only when no `committed` line was printed: push whenever `committed` is
     printed. A run that writes nothing but finds the copy uncommitted, as an earlier
     run left it, says `changed <n>`.
   - `changed <n>`: push the record branch. Push before the next run: a commit that is not on the branch makes the
     next run `unknown`. `changed <n> deleted <k>`: the export
     deleted each item that no account holds open and that was already marked closed, with its answer, receipt and
     sightings file, and printed one `deleted <path>` line each. Each path is relative to the copy folder; under `--all`
     the line starts `<id>: `. The commit message starts `DELETE:` and lists each deleted path of the checkout.
     A `sightings unknown: <path>` line names a sightings file the export could not read: its item was not
     deleted. Fix the file by hand to `{"open": [...]}`, never delete it: a missing file reads as no account holding the item open. Then export again. Never restore a deleted item.
   - `not committed: <why>` (exit 3): the copy was written. Do what the line says: fix what git names, commit the copy
     folder by hand and push, or export in the record branch's own worktree. A message for deleted docs starts `DELETE:`
     and lists each path.
   - `checks unknown: node is not installed` (exit 2): the copy was written and nothing was committed. Once node runs,
     export again: that run checks the pictures and commits the copy. Then push.
   - `held item <n>: <sentence>` after the verdict line (exit 4): after `changed`, the copy was written and committed; push it as for `changed`. After `same`, push only when `committed` was printed. The page would
     draw that item's picture wrong. Fix the item, export again, and do not republish while one is held.
   - `refused`: nothing was written or committed. The reply names each find: the file, the JSON path and
     the kind, never the value. Fix the item on the page first, then run the steps again.
   - `unknown`: nothing was written. Say the line in the reply. A missing collection folder or marker, an
     emptied collection and a crash (exit 3) are the usual causes.

The copy holds one JSON file per doc, `<collection>/<doc id>.json`, and `page/designData.json`. The mockups live
in the page's `designData` block, not in the database.
The scan reads shapes: tokens, keys, cookie and auth headers, named cookies set with `=`, bare bearer or basic credentials,
passwords, URL query secrets and credentials in a URL. It reads secret, token, key or cookie names in any case form set to a random-looking value
(`API_SECRET=...`, `apiKey: ...`). It also reads email addresses,
phone numbers and postal addresses (street, PO box, "City, ST ZIP"). A personal fact in plain words, such as an employer or a city name alone, passes.
A password word with a placeholder, a mask or a plain word as its value, and only blanks or plain prose after it on
its line, passes. Prose is a function word, then letter words. After a `,` `;` or and/or/but/is/are, a later word on the
line that is no function word refuses. The `,` `;` or `.` that ends the value does not count. So `none, then swordfish`
passes, and `none and swordfish` does not. `PWD=<path>`, a no-reply address and the ssh remote of a public git host pass
too. So does a `key` that ends one of nine everyday words (monkey, hotkey, turkey, turnkey, donkey, whiskey, jockey,
hockey, lackey), when the word starts at a non-letter or the string start: `turnkey=` passes, `superturnkey=` refuses.

Cost: one list call per page of each collection, one python process, one read of the transcript from its end and one of each agent transcript, 7 git
starts for the check (one the fetch), 3 more for `--from-session` (and up to 2 `git show` to read the registry on the
record branch), 3 to find an uncommitted copy (3 more on a run that writes nothing), and up to 6 more with one commit when there is
one. No timer, no watcher.

### A fetched folder

`--check`, `--all`, `--merge` and an export with no transcript read a folder, not the transcript. Use
`ArtifactData list <collection>` with `out_dir` set to one new folder, and `query.limit` 1000.
Follow `next_cursor` until it is empty. A list call that errors, or that ends with a cursor still
pending, stops the run: touch no `.complete` file and run no export. A missed cursor page leaves its docs
stale in the copy. After the last page of a collection, touch `.complete` in its folder. An empty collection
is an empty folder with that marker. Make the folder by hand if the tool wrote none.

## Register and cite an artifact

Each claude.ai artifact a repo holds is one entry in the `artifacts` key of its extras file
(`python3 ~/.claude/lint/layout.py artifacts <repo root>` prints them). An entry has `id`, `role`, `export` and
`links`. `export` is the entry's git path under the record branch, or `false` for a page the repo holds and never
exports. It is required, and the waiting page cannot be `false`. `links` is a list of `{account, url}`, one per
account label, such as `work`, never an email or an account UUID. A session opens the link for its own account: with no account passed, `layout.waiting_page` reads `session_account`. When it has no account label, or its account has no link in the entry,
`layout.waiting_page` returns the entry's first link. An export with `--account` instead skips an entry that has no link for that account, and prints `skipped - no link for account LABEL; rebuild it from git and add the link` (`export_page.py`). The lease holder adds a new account's link when it takes `lease/triage`. That duty is prose. The roadmap step that would add a check is `triage-take-registers-page-link` (registers a missing account link at lease take); its record is on `origin/roadmap`. An entry-level `url` or `account`
is refused, with the remedy to move it into `links`. A role other than `waiting-page` also has `collections`,
the collections to export. An empty list (`"collections": []`) makes a page-only entry: its page and files export, and
no database does. `id` is a slug of 32 characters or fewer. The role `waiting-page` marks the repo's waiting page.
Its default collections are the six above. A hosted repo (`layout.hosted_page`) reads as its hosted address. In any other, `layout.waiting_page(root, account)` reads that account's link (`layout.link_for_account`), else the
first. When that entry has no link, the old `waiting-page` key is the fallback.

A decision or a debt cites an artifact as `artifact:<id>`, never by its link. A link breaks when a page moves, and
the registry then needs one edit. `python3 lint/check_artifact_cites.py` refuses a bare link and an unregistered id
in decisions and debts. A brief or a handoff is a working file, and the check does not read it. The roadmap steps
of a repo may still hold links. List them for triage to move with `python3 ~/.claude/lint/check_artifact_cites.py --root <repo root> --steps list`.

## Before you switch Claude accounts

Run this once before the account, the org or the machine changes. It copies every registered artifact, not only
the waiting page. A page that moves loses its read access, and the repo then holds its last copy.

1. Check out the record branch in its own worktree, as "Keep a copy in the repo" step 1 says.
2. Make one new folder. For each entry of the registry, make `<folder>/<id>/`. In it, run `ArtifactData list` for
   each collection the entry lists, with `out_dir` set to `<folder>/<id>`, `query.limit` 1000, and
   `next_cursor` followed until it is empty. A list call that errors, or that ends with a cursor still pending,
   stops the run for that artifact: touch no `.complete` for it. After the last page of a collection, touch
   `<folder>/<id>/<collection>/.complete`. Make the folder by hand if the tool wrote none. Also save the page from `Artifact` action `read` to `<folder>/<id>/page.html`,
   and each file of `Artifact` action `list` scope `files` to `<folder>/<id>/files/<path>`.
3. Run `python3 ~/.claude/skills/waiting-page/export_page.py --all <repo root> --fetched <folder> --worktree <worktree>`.
   It prints one line per artifact, `<id>: <verdict>`, with the verdicts of a single export, or
   `<id>: skipped - no export` for an entry held with `"export": false`, which needs no folder. When the session
   can read only one account's pages, pass `--account <label>` with its own account's label from the registry; without
   it, each page the session cannot fetch prints `<id>: unknown`. An entry with no link for that label prints
   `<id>: skipped - no link for account <label>; rebuild it from git and add the link`, needs no folder and writes
   nothing. An entry with a link for the label exports, whatever its other links. A label no link holds, or an empty
   one, prints one `unknown` line, writes nothing and exits 2. The page and each
   text file are scanned like the docs; a find refuses that artifact only.
4. The script makes at most one commit, of the export folder of each artifact whose line says `changed`, and never
   pushes. Push the record branch when it prints `committed <hash>`. A commit with deletes starts `DELETE:` and lists
   them. `not committed: <why>` (exit 3): do what the line says, as in step 4 of "Keep a copy in the repo". With node
   missing, `checks unknown: node is not installed` means no artifact's folder was committed (exit 2).
   A `refused` artifact wrote nothing, so its folder is as it was. An `unknown` one wrote nothing too. A `checks unknown: collections lack <name>` line is not a verdict: its artifact wrote the copy, says `same` or `changed <n>`, and exits 2. Say each such line in
   the reply, and fix the cause first.

Cost: one list call per page of each collection of each entry, one python process, 6 git starts per entry for the
check and 3 to find an uncommitted copy (3 more for an entry that writes nothing), plus one fetch for the run, and one
commit when there is one. No timer, no watcher.
