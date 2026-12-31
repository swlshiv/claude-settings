# One layout for every repo

## The ruling

Every repo keeps each kind of file in the same place. One file in claude-settings, `lint/layout.json`,
names each place. Every shared tool reads its paths from that file through `lint/layout.py`. No tool
holds a record path of its own.

Three questions place a file:

1. Is it current truth or history? Git keeps history. A repo has no history folder (`FORMER/`,
   `RETIRED/`, `archive/`).
2. Does it die when its work ships? A plan dies. A spec stays.
3. Does every repo have one? Then it is a core kind. Only repos with screens have a screen kind. Only
   one repo has an extra kind.

The layout:

- Core, every repo: `CLAUDE.md`; `AGENTS.md`, a symlink to `CLAUDE.md`; `.claude/rules/`;
  `docs/decisions/`; `docs/debts/` with `README.md`; `docs/plans/`, each plan deleted
  when its work ships; `docs/specs/`, how a shipped feature works now.
  Also `docs/todo.md`, the tasks a session catches. (Owner, 17:57 CST Dec 6 2026, relayed by the session that started the lane: he approved retiring claude-settings' todo items. Its open items were ported to roadmap steps; the done ones landed on main. The parent lane's pick, not the owner's: the file stays as an empty stub and the `todo` kind stays in the layout for repos that keep a todo file.)
- Optional (`debt-notes` in `lint/layout.json`): `docs/debts/notes.md`, only where an old notes file remains. It takes deletes only.
- Optional (`records-index` in `lint/layout.json`): `docs/records.md`, generated where a repo keeps records. A repo that lists it in `.gitignore` does not track it (claude-settings does, ruling 111c, the generated pages leave main, Dec 4, 2026).
- Repos with screens add: `docs/design/` (`DESIGN.md`, `mockups/`, `reference/`); `tokens/tokens.json`;
  `shots/`, ignored by git.
- Repos with a `map.config.json` add `docs/map/`, the plain-English map that skill plain-english-map writes.
- A repo names its own extra kinds (home's `records/`) in its extras file, `.claude/layout-extras.json`.
  An extra kind never replaces a core or screen kind. The extras file marks the repo as rolled out only with
  its own key, `"rolled-out": true`. An extras file with no mark leaves the repo at its legacy folders. Its keys
  that are not about folder placement (`waiting-page`, `kind`, `caution`, `visibility`, `devices`, `roadmap`)
  are read whenever the file exists.

A repo that has not rolled out is read at its legacy folders, the ones each tool read before the
layout. So no tool changes its verdict on a repo before that repo moves its own files. A kind that one
repo keeps in a place of its own (q_max's `specs/todo.md`) is read there until that repo moves it.
The layout's `legacy-repos` map holds that place, keyed by the repo's GitHub name. A rolled-out repo's extras
file may repeat the path that this map keeps for the kind. It may never name another path. The last roll-out deletes both legacy maps.

Sim Manager's reading, not the owner's words: a repo's `waiting-page` entry in its extras file holds a list of page addresses, one per account. The owner said "like 2-3". `lint/layout.py` `live_pages` returns every link of each repo, and `skills/waiting-page/stale_pages.py` judges the repo by the links it could read: a link left unread while another link of the same repo was read is listed as `other-account`, with no re-file line and no exit 1. When none of a repo's links was read, a not-found link of that repo gets the re-file line. A session that makes its own page adds its page to the list and never replaces another's: `lint/layout.py` `set_waiting_page` replaces only the link of the same account label. With no account given, `waiting_page` returns this session's own link: `session_account()` maps the UUID in `CLAUDE_CODE_ACCOUNT_UUID` to a label in `account-labels.json` under `${CLAUDE_CONFIG_DIR:-~/.claude}` (outside any git checkout), and `waiting_page` returns that account's link, else the first link (`lint/layout.py`).

- Owner ruling, 2026-10-22: the same folders in every repo, not a per-repo declaration.
- Owner ruling, 2026-10-17: claude-settings moves first. Each child repo moves in its own roll-out.
- Owner ruling, 2026-10-20: no copied `DESIGN.md` template. Each repo's `DESIGN.md` points at the shared
  design ideas.
- Owner ruling, 2026-10-26 (o15 answer a): the layout gets a core `todo` kind at `docs/todo.md`, with a
  legacy entry for each repo that keeps its tasks elsewhere.
- Owner ruling, 2026-10-27 (waiting-page item 29 a) and 2026-10-28 (item 3 a): a repo counts as rolled out
  only with `"rolled-out": true` in its `.claude/layout-extras.json`, a mark separate from its other keys. A repo
  that holds the file only for a `waiting-page` key is not read as rolled out.
- Owner ruling, 2026-10-28 (waiting-page item 32, answer c): home gets its mark at its own roll-out, not
  before. Home's roll-out (home PR 370) landed with the mark on 2026-10-28.
- Owner ruling, 2026-11-25 10:19 CST: "it should be a more outcomes based plan as well ie any repo that pulls in claude settings ought to be able to know how to properly be using files yanno rather than just keeping it all in one area".
- Owner ruling, 2026-12-06 12:31 CST (typed in the Sim Manager's chat, relayed by the Sim Manager): "it's more like there'll be a list of addresses that need to be tried because acounts will have access to different pages at any given time, and yet currently sessions just replace the link with their account's page rather than having like 2-3 links - make sense?"
- Owner ruling, 2026-12-11 15:59 to 16:12 CST (answer to the question box of lane `layout-newest-link`): picked "Parts 1 and 2", knowing the Worker move (decision `page-moves-off-claude-artifacts`) may make part 2 unneeded. Part 1, PR 4636 (merged as commit d3b9996c93): `lint/layout.py` `live_pages` reads every link, and `skills/waiting-page/stale_pages.py` `main` judges per repo with an other-account verdict. Part 2, PR 4638 (merged as commit 7af7a1d02b): the session picks its own link by account UUID (`lint/layout.py` `session_account`), mapped to a label in a private file. The owner's words of 2026-12-07 20:04 CST and 2026-12-11 led to it.
- Files that many lanes edit: where they go is in this record; how their lines are shaped is in `lists-one-line-per-item`.
- A move keeps each file name. No record is renumbered. A rename of a numbered record only shortens a long name (one-shared-record-stamp).

Reason: the tools disagreed on where records live. `lint/ste_lint.py` read `docs/decisions` by default,
and this repo keeps its records in `docs/decisions/`, so its gloss collapse never ran here. Four tools held
four copies of the path (building-allow-list-is-the-constant).

Kind: process
Home: lint/layout.json
Home: lint/check_layout.py
