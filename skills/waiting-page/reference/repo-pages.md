# Repo pages

Read this when a repo makes its waiting page, when its roadmap block changes, or when `page.html` changes.

On a moved repo, each `ArtifactData`, `ArtifactComments` and `Artifact` step here has its git form, or none, in the table in `SKILL.md` ("On a moved repo: git in place of ArtifactData").

## Make a repo's page

Triage runs this when `python3 ~/.claude/lint/layout.py waiting-page <repo root>` prints `unknown`.
The repo has no page. The coordinator-and-triage setup is the grant: the first triage does this, with no
separate grant. It never marks the repo rolled out.

A `swlshiv` repo runs one command in its checkout, as the holder of `lease/triage`. Take the lease with
`~/.claude/bin/lease take triage`, then run
`python3 ~/.claude/skills/waiting-page/store_write.py --branch roadmap --setup`. Its page is the hosted
one, with no artifact, deploy or key. The repo's first `store_write.py` write does the same, with 40 zeros
as `--tip` when origin has no `roadmap` branch. Either starts a missing branch, and sets `hosted: true` and
`identity` in `meta/page`. It refuses each of these: a live artifact page that the extras file of the default branch or of the
checkout names; a default branch it cannot read; a `record-branch` other than `roadmap`; and a
`shivinate7` origin. Each refusal names the fix (`skills/waiting-page/store_write.py` `setup_refusal`;
`skills/waiting-page/test_store_write.py::SetupNoBranch`). End with
`python3 ~/.claude/lint/layout.py waiting-page <repo root>`, which prints the page's address.

Only a repo outside the `swlshiv` account, or a fork (a worktree whose work never reaches main), makes an
artifact page by the steps below. A fork makes its own page and writes its own `waiting-page`
key. It never reuses main's.

1. Load the `artifact-capabilities` skill.
2. Publish `page.html` from this skill folder as a new private artifact with the capabilities
   `db`, `comments` (the full form, `{comments: {}}`) and `assets`, all declared before the publish. Before you publish, set the page's
   `<title>` to "CNS: <repo>" (owner, 16:39 CST Dec 10, 2026). Change nothing else. A republish (`splice.carry`) renames an old "Queue", "Roadmap", "Cockpit" or "Queue · Status" title, bare or after a repo name, to "CNS: <repo>" (bare "CNS" when there is no repo name). A title already in the new form, and any other title, carries as is. A page
   published with only `db` keeps working and wakes no one. Republish it with all three capabilities
   to turn on the wake.
3. Triage writes `meta/page` with `checked`, an empty `parked` and `identity`. Take `brand` and `icon` from
   `python3 ~/.claude/lint/repo_colour.py identity <repo root>`. It reads the repo's own extras keys
   `waiting-page-colour` (#rrggbb) and `waiting-page-icon` (an .svg or .png path in the repo) first,
   then `docs/design/repo-colours.json`. Exit 2 means the colour is unknown: leave `brand` out. Never
   invent a colour. The page still checks each text colour for 4.5:1 contrast.
4. Set the URL: `python3 ~/.claude/lint/layout.py set-waiting-page <repo root> <url> [<label>]`. `label` is a
   plain name for your Claude account, such as `work`, never an email or an account UUID (`lint/layout.py` `set_waiting_page`; `lint/test_layout.py::Registry::test_cli_never_writes_a_uuid_shaped_label_into_the_extras_file`). With no `label`, it uses this session's
   account label (see "This session's account" below) and exits 2 when there is none (`lint/test_layout.py::SetWaitingPage::test_cli_with_no_label_exits_2_when_no_account_resolves`). When the repo's extras file,
   `.claude/layout-extras.json`, has a `waiting-page` role entry in `artifacts`, it sets that account's link in the
   entry's `links`: it replaces the account's link, in place, or adds a new account's link first (`lint/layout.py` `set_waiting_page`). A read with no account returns this session's account link when the session map names one, else the first link, which is the account added last (`lint/layout.py` `waiting_page`; `lint/test_layout.py::Registry::test_the_link_set_last_is_the_page_read_with_no_account`). With no such entry, it writes the
   old `waiting-page` key once. Exit 0 wrote it (`lint/test_layout.py::SetWaitingPage::test_cli_writes_the_key_and_exits_0`). Exit 1 means nothing changed: the account's link names the same
   artifact, or the old key is already set. It prints the URL and writes nothing (`lint/test_layout.py::SetWaitingPage::test_cli_second_run_exits_1_prints_the_existing_url_and_writes_nothing`). Exit 2 means the URL is not an
   artifact link, the account is not a plain label, or the extras file cannot be read or written (`lint/test_layout.py::SetWaitingPage::test_a_url_that_is_not_an_artifact_link_is_an_error_and_writes_nothing`; `lint/test_layout.py::Registry::test_cli_never_writes_a_uuid_shaped_label_into_the_extras_file`; `lint/layout.py` `set_waiting_page`). The file alone
   does not mark the repo as rolled out; that is its own key, `"rolled-out": true`, added only in the repo's roll-out.
5. Check with `python3 ~/.claude/lint/layout.py waiting-page <repo root>`.

This session's account. A session reads the link of its own account. When it has no account label, or its account has no link, it reads the first link (`lint/layout.py` `waiting_page` falls back to `links[0]`; `lint/layout.py` `link_for_account` itself never does). Its account UUID is
the environment value `CLAUDE_CODE_ACCOUNT_UUID` (`lint/layout.py` `session_account`). The map `account-labels.json` (`{"<uuid>": "<label>"}`) sits in
`${CLAUDE_CONFIG_DIR:-~/.claude}` (`lint/layout.py` `_account_labels_path`), never in a repo, and maps that UUID to the account label used in `links`.
Record it once per account with `python3 ~/.claude/lint/layout.py account-label <label>`: exit 0 wrote the entry
(other entries stay, and a changed label for the same UUID replaces the old one); exit 2 means the session has no
UUID, the label is not a plain label (never an email or an account UUID), or the map cannot be read or written (`lint/layout.py` `set_account_label`). Checked by `lint/test_layout.py::AccountLabel::test_account_label_writes_this_sessions_uuid_under_its_label_and_exits_0`, `lint/test_layout.py::AccountLabel::test_account_label_keeps_the_other_accounts_entries`, `lint/test_layout.py::AccountLabel::test_account_label_replaces_a_changed_label_for_the_same_uuid`, `lint/test_layout.py::AccountLabel::test_account_label_with_no_env_value_exits_2_and_writes_no_file` and `lint/test_layout.py::AccountLabel::test_account_label_refuses_an_email_or_an_invalid_label_and_writes_nothing`. `lint/layout.py` `waiting_page` with no account uses that label. The `waiting-page` verb and the session-start line (`skills/waiting-page/stale_pages.py` `session_line`) read it that way. The feedback guard does not read this session's link: `hooks/feedback_guard.py` `page_link_check` requires the reply to name the link of the account the newest write went to. With no UUID, no map, a map that cannot be read, or no entry for the UUID, `lint/layout.py` `session_account` gives no label, and it reads the first link as before (`lint/test_layout.py::Registry::test_page_without_an_account_reads_the_session_accounts_link_else_the_first`). It reads the environment and the account-labels.json map only, never `~/.claude.json` (`lint/layout.py` `session_account`).

A local session can write to the database (measured on the Mac, Oct 26). A Windows session is
unmeasured.

## Update the roadmap block

The roadmap build makes the Status tab's data, the roadmap block. The page writer alone
publishes the page file, so the repo has one page and one publisher. The skill roadmap publishes nothing.
On a moved repo this section does not apply: the Status tab takes `waiting/status.json` instead (skill roadmap, "Publish the roadmap block").
The Status tab shows three lists: work in progress, recently landed and open items.

1. Build the roadmap block: `python3 ~/.claude/skills/roadmap/build.py --repo <checkout> --block --out <block file>`
   (add `--live <file>` as the skill roadmap says). The live file's pull rows carry `createdAt` (GitHub's
   `created_at`), `held` and `reviewLog`. Only the joint line (`stale_draft_pull`) reads `createdAt`.
   A pull is `held` when a hold list names it (no role keeps one now).
   A pull is `reviewLog` when it has a posted review log. Both are JSON bools, omitted when false or unknown.
   Its item rows carry `lane` when the page item has one. Its `landedPulls` rows are the pull requests
   closed in the last 14 days with the default branch as base, each with `number`, `branch`, `head` and `merged`, `title` and `mergedAt` (GitHub's `merged_at`) on a merged pull, and `replacedBy` on a pull the tool closed as replaced (the number in its newest pointer comment, `Replaced by #N`). Exit 1 with `todo step with an open PR`
   lines still writes a valid block: splice and publish as usual, then add a `Step:` line for each named step to its pull's body, or close the pull. Exit 1
   with `stalled step:` lines does the same: splice, publish, then dispose each one (a step: set it `todo` or
   `done`, or write its `paused` field; an item: re-route it, close it, or resume its lane). The unknown
   lines (`stalled step: unknown (...)`, `stalled step: items unknown (...)`) exit 0 and need no disposal.
2. Read the live page with `Artifact` action `read` and save it. Never build the new page from an
   older copy: the live page holds the designs for the items still open.
3. Splice: `python3 ~/.claude/skills/waiting-page/splice.py --page <live page> --block <block file> --out <new page>`.
   It replaces the roadmap block, from `<!-- roadmap:data -->` to `<!-- /roadmap:data -->`, and keeps
   every other byte, the `designData` block among them. It refuses a page with no roadmap block or an
   unclosed one. A page that predates the roadmap block has none: first carry it into the template
   (`splice.py --page <skill folder>/page.html --carry <live page> --out <carried page>`), then splice
   the block into `<carried page>`.
4. Publish `<new page>` to the same URL with the capabilities `db`, `{comments: {}}` and `assets`, declared before the publish. One publish
   at a time, never with `force`. Whether the database stays is unmeasured until the step 4 live
   check of "Update a repo's pages".
5. A design republish ("Add a design", step 5) is the same act the other way: it changes only the
   `designData` block of the live page and keeps the roadmap block.

Page URL keys and the retired roadmap URL: skill `roadmap`, first paragraph.

## Update a repo's pages

Each repo's page writer republishes its own repo's page after `page.html` changes (owner, 13:17 CST
Dec 13, 2026; decision `page-stale-publish`). The turn-start line tells it when the page is behind.
The pages are every link of the waiting-page entries in the repos' extras files,
else their old `waiting-page` keys, read by `live_pages()` in `~/.claude/lint/layout.py`. Fetch each link:
`stale_pages.py` judges a repo by the links it could read, and lists an unread link of a read repo as
`other-account` (a page this account could not read: no re-file line, no exit 1).

1. Fetch each page with `Artifact` action `read` into one folder, as `<artifact id>.html`. A page
   that cannot be read gets an empty `<artifact id>.unreadable`. A read that gives a summary, not
   raw HTML, or that does not name this account a writer, is unreadable too. Write an empty
   `<artifact id>.notfound` instead only when the read says "not found" AND `Artifact` action `list`
   with scope `all` holds no such id. Page the list to its end (`page_token` until none is returned)
   before an id counts as absent. Any other failed read stays `.unreadable`.
2. Run `python3 ~/.claude/skills/waiting-page/stale_pages.py <folder>`. It names each page that is
   `behind`, `unknown` or `not-found` with its owner, and exits non-zero. An unread page is never
   current. A `not-found` page is reported with the claude-settings waiting page as the place to re-file that
   repo's items: the URL recorded in the extras file of the claude-settings checkout that holds the script. The
   script does not fetch that URL. The target reads `the claude-settings waiting page is unknown` when that checkout has no page, its
   extras file cannot be read, or its page has a `.notfound` or `.unreadable` marker in the folder. The check
   never repoints a page: the owner decides.
3. For each `behind` page, build the page to publish from the live page you fetched in step 1, never
   from plain `page.html`, as "Keep the page on main's code" step 2 says:
   `stale_pages.py --page <fetched page> --write <new page>`.
   `--write` carries the live `designData` block, roadmap block and `<title>` text into main's page, byte for byte. A live
   page with no roadmap block gives its `designData` block, and the template keeps its empty roadmap
   block. The carry refuses, with nothing written and the verdict `unknown`. It refuses when the template
   lacks either block, when the live page has no `designData` block, or when either file has a
   broken or doubled block. Before the republish, check the pictures of the open items against `<new page>`, never the live page:
   `python3 ~/.claude/skills/waiting-page/export_page.py --check --fetched <items folder> --page <new page>`, one `<items folder>` per behind page. It holds
   the `items` and `answers` of that page's own artifact, fetched as `copies-and-accounts.md`, "A fetched folder", says (`ArtifactData list`
   on that page's `url`, `.complete` after each last page), never this repo's copy. It writes nothing. Hold the republish on any exit but 0, as in the other two
   republish routes (exit 4 a held item, exit 3 `checks unknown`, exit 2 no page file). Republish `<new page>` to the same URL
   with the capabilities `db`, `{comments: {}}` and `assets`, declared before the publish, one publish at a time, never with `force`. A
   republish of plain `page.html` drops the open items' designs and the Status tab.
   `stale_pages.py` empties both blocks before it compares, so it cannot tell that `designData` was lost: it
   reads such a page current. It does flag an empty roadmap block (`roadmap block: empty on <owner> page`, exit 1):
   bake it ("Update the roadmap block"). After the publish, re-read the republished page (`Artifact` action
   `read`) and check that its `designData` block equals the one in the page you fetched in step 1.
4. Update one page first, then read its items: they must all still be there. Until this live check is run,
   it is unmeasured whether the database and its saved answers survive a republish.
5. Run the command again. The batch report lists its verdict line, with each `unknown` or `not-found` page
   and its owner.
