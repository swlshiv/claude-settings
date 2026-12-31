#!/usr/bin/env python3
"""Copy an artifact's page, its files and its database into the repo, build the database back, and merge a copy into a live page (skill waiting-page, decision waiting-data-in-repo).

Four modes: export (--from-session or --fetched, --out), rebuild (--rebuild, --batches), merge (--merge, --live, --batches) and --all.

Export, the writer's step at each wake and before each republish:

    python3 ~/.claude/skills/waiting-page/export_page.py --from-session --out WAITING_DIR --page FETCHED.html
        [--account LABEL] [--allow-empty COLLECTION] [--no-commit]

The docs are those of the newest `db_list` chain of each collection in this session's transcript (session_lists.py), so
no session picks or types a record. One `unknown` or `refused` line, with nothing written, when a collection has no list,
a chain did not end, a count differs, a doc is `tooLarge`, a list is of another page or ran with `asLevel` or a filter,
only an agent listed, --account is not the label of the listed page's link (a link with no label takes any), the set's
first list is older than a write to the page by this session or an agent of it, or than an agent's list of the page, or it
is older than the last commit on the copy folder and that commit did not use this set. The commit names its set in a
`Page-set:` line.
With no --account it prints the label of the listed page's link. With no --page it is `refused`: the docs alone would
leave the copy's `page/page.html` old. It is `refused` too unless FILE's sha256 is that of `index.html` in the newest
successful `read_file` of the listed page in this session's own transcript, one that gives a sha256, and no publish of
the page by this session or an agent of it came after that read.

The folder form, `--fetched DIR` in place of `--from-session`, is refused when this session's transcript can be read.
With none (the cloud is unread) it runs and prints that the copy is unproven. --all, --check and --merge keep it.

DIR holds `<collection>/<doc_id>.json` for each of the six collections, as `ArtifactData list ... out_dir=DIR`
saves them; an empty collection is an empty folder. A script cannot call that tool, so the session fetches first.
The session touches `.complete` in each collection folder after the last list page, so a fetch that stopped early
shows: a collection with no marker is unknown. A collection that is empty now while the copy holds docs of it is
unknown too, unless the session names it with --allow-empty.
Every account's page shares one copy. With --account LABEL, the export records in `sightings/<item id>.json` whether
this account's page holds each item open; a fetch that lacks the item leaves the record as it was. Without --account the
export runs none of the closed rules below. A closed item leaves the copy with its answer (keyed by its id, or naming it
in `item`), that answer's receipt and its sightings file only when an export with --account fetches it closed, the copy
item is already marked closed by an earlier export, and no account's latest export holds it open. An item waits while
the page holds an answer tied to it. An arbiter ruling is never deleted, and a new one is copied; a fetched row with
`arbiter: false` is no ruling. An export with no --account deletes nothing. The match is the doc key, never `n`.
Another closed item the copy does not hold is copied only while the page holds its answer. A doc the fetch no longer lists
stays (decision waiting-data-in-repo), but for one, in an export whose fetched `meta/page` holds `hosted: true` (the
switch's own export): an answer the copy holds for an item (keyed by its id, or naming it in `item`) that the fetch lists
as open, and lists no more itself, leaves the copy, with or without --account, so git, the store after the switch, never
shows a withdrawn answer as saved. In every other export that answer stays: another account's copy of the page may lack
it. An item the fetch does not list keeps its answer. Each delete prints
`deleted <path>` before the verdict, the path relative to WAITING_DIR. A sightings file that cannot be read prints
`sightings unknown: <path> ...`; its item is not deleted and the file is left as it was. These rules are the waiting
page's: another role's `items` collection, and --rebuild or --merge with --collections, keep a closed doc.
WAITING_DIR is the `waiting-data` folder of the record branch (`layout.py path <root> waiting-data`). With --page,
the page's bytes land in `page/page.html`, and its designData block in `page/designData.json`. A file is written
only when its bytes differ.
The commit step also writes `view.json` beside the copy (view.py: the open items and rulings the phone page
reads), in the same commit. It is derived: `changed N` does not count it, and a copy that did not change makes no diff.
`status.json`, the hosted page's Status data (`roadmap build --status-json`), is no doc: committed, not counted. The commit
step builds it again when HEAD's roadmap/data/steps changed since the file's own build (`build.stepsTree`; no file counts
as changed), so such a run commits it even when no doc changed. What that build cannot read it keeps from the old file
(keep_unread). A build that writes no whole file prints one line and the old file stays.

Before a commit, in a checkout whose roadmap data holds the settle mark, the commit step files the `Step:` lines of
merged pull requests on the step files (`build.py settle`, decision stalled-steps). The same commit holds those step
files, the mark and the status file built from them, so a clean copy can get a commit too. A step file with uncommitted
edits stays out, also one made while GitHub is read. Pulls merged into the repo's default branch count. A run that may
not commit settles nothing, and a commit that fails puts back what settle wrote. A read that fails prints `steps not settled: <why>`, changes
no step and leaves the exit code as it was.

An export into a git checkout, --all too, first runs the "Record branch check" below, so a checkout that fails it is
`unknown` and nothing is written or committed. One difference: a copy folder with no commit yet, a repo's first export,
passes when HEAD holds the record branch tip. A run that exports then commits what is uncommitted in the copy folder, and
no other path but what settle wrote, so what else is staged stays staged. A clean copy folder gets no commit unless a
step settled or status.json is stale. A run that writes nothing but
finds the copy uncommitted, as an earlier run left it, says `changed` and not `same`. It never pushes: the session
pushes, under the roadmap-one-writer guard. A commit that deletes starts `DELETE:` and lists each deleted
path of the checkout. --all makes at most one commit. --no-commit writes the copy and makes none. A folder in no checkout
is written and not committed.
It commits only on the record branch or on a detached HEAD that holds its tip, never on a lane branch, and never when
a copy folder is the checkout root. It prints `committed <hash>`, or `not committed: <why>` and exits 3 with the copy
written: before the verdict in a single export; under --all after the last artifact line, but before the page's
line when its copy did not change. A run whose picture check did
not run because node is missing commits nothing, under --all for no artifact, and exits 2.

Verdict, one line, then exit:
  changed N  N files written or deleted in WAITING_DIR, or left uncommitted there by an earlier run; exit 0. `changed N
             deleted K` when K of them were deletes
  same       nothing differs; exit 0
  status.json committed <hash>, not pushed    no doc differs and the run committed status.json; exit 0
  steps committed <hash>, not pushed          no doc differs and the run committed settled steps, no status.json; exit 0
  refused    a value or key has the shape of a secret or of personal data; one line per find (file, JSON path,
             kind, never the value); nothing is written; exit 1
  unknown    a collection folder or its marker is missing, a file is not one JSON doc, a collection emptied, the
             page has no or two designData blocks, or the checkout fails the record branch check; nothing is written; exit 2
  unknown    the run crashed (one line, nothing written); exit 3
  not committed: <why>   with a `changed` verdict: the copy is written and not committed; exit 3, or 2 with node missing
Picture check, with --page: after the copy is written, each fetched item that carries a picture and that the page draws as an
open decision (not closed, not a ruling, not answered) is run through check_designs.mjs, the page's own `pictureProblem` in
Chromium (page_check.py is the one home). A miss prints `held item <n>: <the page's sentence>` after the verdict line, one
per item, and the run exits 4: fix the item, export again, and do not republish while one is held. A check that cannot run
(no node, no Playwright or Chromium), or an open pictured item with no page file, prints one `checks unknown: <why>` line
before the verdict; the copy is written. With node missing the run exits 2 and makes no commit. For each other cause the
exit code and the commit are as without checks. The checker gets the fetched answers
(`--answers`) and skips an item the page's own `isAnswered` draws as answered. One time budget (page_check.CHECK_BUDGET)
spans the items of a run: items left unchecked when it runs out print `checks unknown: time budget spent, <k> item(s) not
checked`, with the exit code as without checks. Under --all, a waiting-page entry whose own `collections` lacks `items` or
`answers` runs no check: it prints `<id>: checks unknown: collections lack <name>`, its copy is written, and the exit is 2.
Every doc is scanned, as parsed JSON, before the first write: each string value, each key, each doc id and each
10 or 11 digit number (a phone). The page text and each supporting text file are scanned as text with the same
shapes, except that a version pin such as `react@18.3.1` and a retina name such as `logo@2x.png` are not emails.
Credentials in a URL, `scheme://user:password@host`, refuse on any host, an IP host too. A file that is not UTF-8 is
read as latin-1; only a file with a NUL byte is binary and not scanned, whatever its name. Only the shape counts:
words such as "token budget" or "password manager" pass. So do a password word with a placeholder, a mask or a plain
word as its value and only blanks or plain prose after it on its line (a function word, then letter words, with no
non-function word later in the line after a `,` `;` or and/or/but/is/are; the `,` `;` or `.` that ends the value does
not count),
`PWD=<path>`, a no-reply address and an ssh remote of a public git host.
A personal fact in plain words passes too. A postal address (street, PO box, "City, ST ZIP") is a shape.
A doc is written with sorted keys, two-space indent and a final newline, so an unchanged doc is byte-identical. A doc no
longer fetched stays in a waiting collection folder, and a fetch cut short is unknown by its marker. A collection outside the six, from another role's registry entry, still mirror-deletes.

Check, before a republish, writes nothing:

    python3 ~/.claude/skills/waiting-page/export_page.py --check --fetched DIR --page FILE

The same item checks. A miss prints its `held item` line, exit 4. Else `checks pass`, exit 0. Unknown: `checks unknown: <why>`,
exit 3, which includes `checks unknown: time budget spent, <k> item(s) not checked`; a held item (4) wins over it. The writer
holds the republish on any exit but 0: a check that cannot read its input fails, never passes.

Check, after a batch write, writes nothing:

    python3 ~/.claude/skills/waiting-page/export_page.py --check --fetched DIR --batches BATCH_DIR

A card is a `set` entry of `items` in BATCH_DIR/batch-*.json. Each card the fetched `items` folder lacks prints
`lacks <doc_id> n=<n>`, exit 4. Else `batch on page`, exit 0. Unknown, exit 2: no batch folder, no card in it, a batch
file that is not a list of entries, or a fetch with no `items` marker.

Rebuild, the recovery path. It reads only the repo copy, never the live page:

    python3 ~/.claude/skills/waiting-page/export_page.py --rebuild WAITING_DIR --batches OUT_DIR [--collections NAME ...]

Writes OUT_DIR/batch-NNN.json, each a JSON list of at most 50 `{op: "set", collection, doc_id, data}` entries and
under 900,000 bytes, one entry per doc in WAITING_DIR except `page/`, `sightings/`, `view.json` and `status.json`, and prints `batches K docs N`.
A closed item the owner marked read (`dismissed`, with no later `replied`) that is no arbiter ruling, its answer and its
receipt get no entry, in --merge too. A closed item that is not marked read is kept with both. With --collections, `sightings/` is a folder like any other and no closed item is special. The session
sends each list as an `ArtifactData batch`. Unknown, exit 2: a missing or empty WAITING_DIR, a folder in it that is
neither one of the six collections (or the `--collections` names) nor `page/`, or one doc over the byte cap.
For an artifact other than the waiting page, `--collections NAME [NAME ...]` names its collections (the registry
entry's `collections`). They replace the six as the allowed folders, and a batch entry's `collection` is the folder
name. A named collection with no folder is empty and fine; a folder not named is unknown, even one of the six.
`--collections` without `--rebuild`, a name that is not a collection slug, or the name `page` is a usage error, exit 2.

Every artifact, the step "Before you switch Claude accounts":

    python3 ~/.claude/skills/waiting-page/export_page.py --all REPO_ROOT --fetched DIR --worktree RECORD_WORKTREE
        [--allow-empty COLLECTION] [--account LABEL] [--no-commit]

REPO_ROOT holds the extras file with the artifacts registry (lint/layout.py `artifacts()`). DIR holds one folder per
artifact id, each laid out as in a single export, plus `page.html` and `files/<path>` (the page's supporting files).
Each entry exports the collections it lists to its export path under RECORD_WORKTREE (the waiting page: the
waiting-data folder; any other artifact: `artifacts/<id>/`), with the same scan and copy as one export. Any role's
`<id>/page.html` lands at `page/page.html` there, and `<id>/files/<path>` at `page/files/<path>`; a waiting-page entry
also exports its designData block. A supporting file no longer fetched stays in the copy; history is the delete.
An entry with `"export": false` prints `<id>: skipped - no export`, needs no folder in DIR, writes nothing and
counts as exit 0. An entry with `"collections": []` is page-only: its page and files export, and no database does.
With --account LABEL, an entry with no link for LABEL prints `<id>: skipped - no link for account LABEL; rebuild it from
git and add the link` and is treated the same way, so a session that can read only one account's pages exports those and
holds the rest. An entry with a link for LABEL exports, whatever its other links. A LABEL that is empty or that no link of
any entry holds prints one line, `unknown - --account ... matches no link of any registry entry ...`, writes
nothing and exits 2. Without the flag every entry exports. A page-only entry whose fetched folder has no `page.html`
prints `<id>: unknown - ...` that names `page.html`, writes nothing and counts as exit 2. Each other artifact prints one line `<id>: <verdict>`, and a find's lines start with `<id>:` too. One artifact's refusal or
unknown leaves its own folder as it was and holds back no other. Exit: 0 when every artifact is changed or same; else
the worst of 1 (refused), 2 (unknown: also a registry that is missing, empty or unreadable) and 3 (a crash); 4 (a held
item) only when none of those happened. The waiting-page entry prints each `held item` line after its verdict, prefixed `<id>: `.

Merge, a second account's copy into a live page. It reads the repo copy and a fetch of the live page:

    python3 ~/.claude/skills/waiting-page/export_page.py --merge COPY_DIR --live LIVE_DIR --batches OUT_DIR [--collections NAME ...] [--live-page FETCHED.html]

COPY_DIR holds the --rebuild layout. LIVE_DIR holds the fetched layout, one folder per collection with its `.complete`
marker. OUT_DIR gets batch-NNN.json files as --rebuild writes them (the same split and caps), with one `set` entry for
each (collection, doc_id) of the copy that the live page lacks. The live page wins: a doc it holds is never written.
A copied item whose `n` is taken, by a live item or an earlier written copied item (sorted doc_id order), takes the next
free `n` above the highest in either folder, and its answer takes the same `n`. A copy answer is not written when the
live page holds its item (it counts in kept-live). OUT_DIR/renumbered.json maps each old `n` to its new `n`, string keys,
written even when empty. When the copy holds page/designData.json, --live-page (the live page's html) is required, and
OUT_DIR/designData.json holds the live page's designData plus each copy key it lacks. The last line is
`batches K docs N kept-live S renumbered R designs D`. Unknown, exit 2: a missing or empty copy, a missing live folder,
a live collection with no marker, a folder that is no collection in either, a doc over the cap, copy designs with no
--live-page or a live page with no designData block, or nothing left to write.
`--merge` without `--live` or `--batches` is a usage error, exit 2. `--collections` works as with --rebuild.

A moved repo: while the page mark (waiting/meta/page.json) on origin's record branch holds `hosted`, an export of the
waiting page into a checkout is `refused`, with nothing written. `true`: git is the waiting page's store. `false`, the way
back: the export that keeps git's newer answers is not built (docs/plans/switch-this-repo-page.md). --rebuild, --merge,
--check and every other artifact still run. No `hosted` key, or no mark file, exports as above. A mark that git cannot
read, or that is not JSON, is `unknown`, with nothing written.

Record branch check, --rebuild, --merge and an export into a checkout. A copy folder in a git checkout: each run fetches the record branch
from `origin` first, and prints `unknown` (exit 2, no batch file) when the fetch fails, when the copy's commit (the last
commit that changed the copy folder) is not the branch tip or an ancestor of it, or when the tip changed the copy folder
after that commit, or when git cannot read it. A copy is in a checkout when its folder or a parent holds a `.git` entry.
A copy with none prints `unknown` the same way (decision waiting-data-in-repo): it names the fix, to check out the record
branch in its own worktree, and needs no git. It also prints `unknown` when lint/layout.py cannot be found to name the
record branch.

Cost: one python process, one read of each file, writes only for a changed doc. A --rebuild or --merge run adds a few git
calls, one of them a fetch from origin. An export of the waiting page
into a checkout adds one `git show` of the page mark. A --from-session export reads the transcript twice from its end and each agent
transcript twice, and adds 3 git starts (and up to 2 `git show` where the checkout has no extras file). An export into a checkout adds 7 git starts for its check, one the fetch, 3 to
find an uncommitted copy, and up to 6 more when there is one to commit. A run that writes nothing adds 3 more to give its
verdict. --all runs the check and that find per artifact,
with one fetch for the run, and commits once. A committing export of the waiting page adds one `git ls-tree`, and when the
steps changed one roadmap build (about 11 s). With a settle mark, a committing export also adds the default-branch read
(two git starts, more where origin/HEAD is unset), the cost of `build.settle` (usually one GitHub read), when a step
settled four git starts for the tree the status build reads, and one `git reset` when its writes are put back. No timer.
"""
import argparse
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.realpath(__file__))
BUILD_SCRIPT = os.path.join(os.path.dirname(HERE), "roadmap/build.py")  # the roadmap skill's build script
sys.path.insert(0, HERE)
import splice  # noqa: E402  the one home of the designData block's span
import page_check  # noqa: E402  the one home that runs the page's picture check

# The same six as lint/layout.py WAITING_COLLECTIONS. A copy, because a single export and the rebuild must run with no
# lint/ beside them: the recovery path may not depend on the repo it recovers (verification-recovery-independent-of-state).
COLLECTIONS = ("items", "answers", "groups", "asks", "meta", "receipts")
ITEMS, ANSWERS, RECEIPTS = "items", "answers", "receipts"
SIGHTINGS = "sightings"  # sightings/<item id>.json: {"open": [account labels whose latest export held the item open]}
# A doc the fetch no longer lists stays: another account's page may still hold it open. An item whose own data says
# closed leaves the copy, matched by its key, never its `n`, with its answer and receipt (decision
# waiting-data-in-repo). An answer alone leaves only in the
# switch's own export (withdrawn_labels).
KEEP_UNFETCHED = COLLECTIONS
COLLECTION_SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")  # copy of lint/layout.py COLLECTION, for the same reason
PAGE_FOLDER, DESIGN_FILE, PAGE_FILE, FILES_FOLDER = "page", "designData.json", "page.html", "files"
VIEW_FILE = "view.json"  # the waiting copy's view (view.py): derived from the copy, written in the commit step, no doc
STATUS_FILE = "status.json"  # the hosted page's Status data (`roadmap build --status-json`), no doc
MARKER = ".complete"  # the session touches it in a collection folder after the last list page
BATCH_SIZE = 50
BATCH_BYTES = 900000  # one ArtifactData batch call stays under about 1 MB
REFUSED, UNKNOWN, CRASH, HELD = 1, 2, 3, 4
CHECK_COLLECTIONS = ("items", "answers")  # what the picture check reads

STREET_WORDS = ("Street", "St", "Avenue", "Ave", "Road", "Rd", "Drive", "Dr", "Lane", "Ln", "Boulevard", "Blvd", "Way",
                "Court", "Ct", "Place", "Pl", "Circle", "Cir", "Terrace", "Ter", "Parkway", "Pkwy", "Park", "Trail", "Trl",
                "Highway", "Hwy")
STATE_CODES = ("AL|AK|AZ|AR|CA|CO|CT|DE|DC|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND"
               "|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY")
# The user part of a URL credential holds no quote, bracket, paren or `|`, so minified code cannot start a match. Two
# template forms are the exceptions, since a templated user is still a user: a braced field with no quote or blank in it
# (`{user}`, `${USER}`, `{{user}}`, `{cfg.user}`, `{user!r}`, `{cfg[user]}`, `${var.db_user}`) and a percent field
# (`%(user)s`).
URL_USER = r"(?:[^/?#\s@:\"'`()\[\]{}|]|\{+[^{}\"'`\s/?#@]*\}+|%\(\w+\)[sd])+"
# A password that starts with anything but a quote or backtick is a literal, even with a `+`, `|`, bracket, paren or a
# later quote in it (`O'Neil2020`). The `@` after it is a credential, whatever follows, a quoted or templated host
# included (`"postgres://u:pw@" + host`, `u:pw@{db_host}`).
URL_PLAIN_PASSWORD = r"[^/?#\s@\"'`][^/?#\s@]*"
# A password that starts with a quote or backtick is the join of two string literals (`"http://h:"+port+"@"`), so it is
# a credential only when a host starts after its `@`.
URL_QUOTED_PASSWORD = r"[\"'`][^/?#\s@]*"
# What may follow the `@` of a quote-led password: a bracketed IPv6 host (`[::1]`), or anything but a quote, bracket or
# `|`, which is code.
URL_HOST_START = r"(?:(?=\[[0-9A-Fa-f.]*:)|(?![\"'`()\[\]{}|]))"
# Everyday words that end in `key`. A lookbehind on the letters before `key` in each (`mon`, `whis`) makes a `key`
# right after them no key word, so `monkey: Banana12345` passes. The stem must start the word (string start or a
# non-letter before it): `commonKey` and `returnKey` hold the stems `mon` and `turn` but are credential names. Any
# other `key`, `secret`, `token` or `cookie` in a name counts, however it is glued to the word before it.
EVERYDAY_KEY_WORDS = ("monkey", "hotkey", "turkey", "turnkey", "donkey", "whiskey", "jockey", "hockey", "lackey")
KEY_WORD = r"(?:secret|token|cookie|" + "".join("(?<!(?<![A-Za-z])%s)" % w[:-3] for w in EVERYDAY_KEY_WORDS) + r"key)"
# A credential name: a key word, then name characters up to the next key word, then `=` or `:`. Each name character is
# read once, so a long name or a long run scans in linear time.
CREDENTIAL_NAME = KEY_WORD + r"(?:(?!" + KEY_WORD + r")[A-Za-z0-9_-])*[\"']?[ \t]*(?P<sep>[=:])[ \t]*[\"']?"
VALUE_CHARS = r"[A-Za-z0-9+/_.~%=-]"  # the characters of a credential value
# The `credential-name` shape looks for the letter and the digit of a value in its first VALUE_LOOKAHEAD_MAX + 1
# characters: a lookahead to the end of a long run, from each key word in it (`key=key=...`), makes the scan quadratic.
# A longer value is matched whole by LONG_CREDENTIAL_VALUE and read once by long_value_is_no_secret.
VALUE_LOOKAHEAD_MAX = 256
# It has no lookahead and no end condition: a value shorter than its bound fails within that many characters, and a
# match takes the whole run, so finditer reads each run once. A key word inside the run starts no match of its own,
# so its value is read only as part of this one: after `key=` + 260 letters, `token: ` + 300 digits + `a` passes,
# because the run ends at the `:` and `token` lies inside the match, so the digits and the `a` are never its value.
LONG_CREDENTIAL_VALUE = re.compile(
    CREDENTIAL_NAME + r"(?P<value>" + VALUE_CHARS + r"{" + str(VALUE_LOOKAHEAD_MAX + 1) + r",})", re.I)
# Each shape is a token or a value that names a person or opens an account. The lookbehinds keep a match
# from starting inside a longer word ("risk-" and "btn-sk-" are not "sk-").
SECRET_SHAPES = (
    ("github-token", re.compile(r"(?<![A-Za-z0-9])(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})")),
    ("api-key", re.compile(r"(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{20,}")),
    ("stripe-key", re.compile(r"(?<![A-Za-z0-9_-])[sr]k_(?:live|test)_[A-Za-z0-9]{16,}")),
    ("docker-token", re.compile(r"(?<![A-Za-z0-9_-])dckr_pat_[A-Za-z0-9_-]{20,}")),
    # `(?<!\d)`, not `\b`: a bot URL, `api.telegram.org/bot<token>`, has a letter before the id.
    ("telegram-bot-token", re.compile(r"(?<!\d)\d{8,10}:[A-Za-z0-9_-]{35}(?![\w-])")),
    ("google-key", re.compile(r"(?<![A-Za-z0-9_-])AIzaSy[A-Za-z0-9_-]{33}")),
    ("gitlab-token", re.compile(r"(?<![A-Za-z0-9_-])glpat-[A-Za-z0-9_-]{20,}")),
    ("aws-key-id", re.compile(r"(?<![A-Z0-9])A[KS]IA[A-Z0-9]{16}(?![A-Z0-9])")),
    ("slack-token", re.compile(r"(?<![A-Za-z0-9])xox[abprs]-[A-Za-z0-9-]+")),
    ("private-key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY")),
    ("jwt", re.compile(r"(?<![A-Za-z0-9_-])eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]*")),
    ("auth-header", re.compile(r"\bAuthorization:\s*(?:Bearer|Basic)\s+\S+", re.I)),
    ("cookie-header", re.compile(r"\bCookie:\s*[^\s=;]+=\S+", re.I)),
    ("session-cookie", re.compile(r"(?<![A-Za-z0-9_.])connect\.sid=\S+")),
    ("url-secret", re.compile(r"[?&](?:access_token|key|sig|token)=[^&\s#]+", re.I)),
    # `scheme://user:password@host`, on any host: a version pin after the `@` is blanked, so an IP host is caught here.
    # The user part holds no quote, bracket or `|`, except inside a template field: minified code runs
    # `"https://a"})];x||y:z@` together. The password may hold them. A quote-led password is code when a quote, bracket
    # or `|` follows the `@`, unless an IPv6 host opens there: `"http://h:"+port+"@"`. Any other password is a literal
    # and always refuses.
    ("url-credentials", re.compile(
        r"://" + URL_USER + r":(?:" + URL_PLAIN_PASSWORD + r"@|" + URL_QUOTED_PASSWORD + r"@" + URL_HOST_START + r")")),
    # The value is captured in a lookahead, so a match ends at the separator and a later password word on the same line
    # (`password:!0};pwd=hunter2`) is a match of its own. found.end(2) is the end of the value.
    # The lookbehind takes `_` too, so a name starts at its run's first character and a long run is read once.
    ("password", re.compile(r"(?<![A-Za-z0-9_])([A-Za-z0-9_]*(?:password|passwd|pwd|_pass))[ \t]*[=:][ \t]*(?=(\S+))", re.I)),
    # The lookbehind starts the local part at its run's first character only: a start at each character re-reads a long run.
    ("email", re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")),
    # Bare "Bearer <token>" or "Basic <credential>" with no header name: 20 or more token characters, so prose such as
    # "Bearer tokens" or "Basic idea" passes.
    ("bearer", re.compile(r"(?<![A-Za-z0-9])(?:Bearer|Basic)[ \t]+[A-Za-z0-9._~+/=-]{20,}")),
    # A name that holds secret, token, key or cookie in any case form (API_SECRET, X-API-Key, apiKey, authtoken, NPMTOKEN,
    # SECRET_KEY_BASE, "clientSecret") set to a literal that looks random: 8 or more characters with a letter and a
    # digit. The key word may sit anywhere in the name; only the everyday words of EVERYDAY_KEY_WORDS are no key word.
    # A match starts at a key word and takes name characters up to the next key word, so each name character is read
    # once and a long name or a long run scans in linear time; the last key word of a name is the one that reaches the
    # `=` or `:`. A number, a "$VAR" or "${{ ... }}" reference and a plain word pass, and so does a label with a word
    # between, as in "token budget: 200000". A second branch takes a value with no digit: 12 or more of [A-Za-z_-] that
    # end the value (end of line, a closing quote, `,`, `;` or `}`) and have no camelCase hump (3 lower-case letters
    # then a capital; a hump after 1 or 2, as in `QwErTy`, is random), so `accessTokenValue`,
    # `localStorage.getItem(` and prose such as "Token: Authorization needed" pass. A letters-only value that reads as
    # words (letters_are_words) passes too, after a `:` only. A 2-3 letter prefix, an environment word and a digit part
    # (`sk-live-ab12`) is a key shape, so it is refused; plain hyphen words (`automations-v3-review`) are a name, so they pass.
    ("credential-name", re.compile(
        CREDENTIAL_NAME + r"(?:"
        r"(?=" + VALUE_CHARS + r"{0," + str(VALUE_LOOKAHEAD_MAX) + r"}[A-Za-z])"
        r"(?=" + VALUE_CHARS + r"{0," + str(VALUE_LOOKAHEAD_MAX) + r"}\d)"
        r"(?P<mixed>" + VALUE_CHARS + r"{8,})"
        r"|(?!(?-i:[A-Za-z_-]*[a-z]{3}[A-Z]))(?P<letters>[A-Za-z_-]{12,})(?=[\"']?[ \t]*(?:[,;}\r\n]|\Z)))", re.I)),
    # A credential value longer than the lookaheads above read: refused when it has a letter and a digit anywhere.
    ("credential-name", LONG_CREDENTIAL_VALUE),
    # A well-known cookie name set with "=" to a value of 8 or more characters with a digit in it.
    ("cookie-value", re.compile(
        r"(?<![A-Za-z0-9_.-])(?:cf_clearance|__cf_bm|sessionid|session_id|sid|csrftoken|PHPSESSID|JSESSIONID)[ \t]*=[ \t]*"
        r"(?=[A-Za-z0-9+/_.~%-]*\d)[A-Za-z0-9+/_.~%-]{8,}", re.I)),
    # A postal address. Street: a house number, one to three capitalised name words (or an ordinal such as 5th), then a
    # capitalised or all-caps street word, so "step 3 on the road map" and "a 2 way merge" pass. A dot ends a name word
    # only after an initial or Mt, St or Ft, and a number after a colon is a time, so "5 PM. Way forward" and
    # "13:44 CDT. Lane 2" pass. PO box: needs the box number.
    ("address", re.compile(
        r"(?<![A-Za-z0-9_.:-])\d{1,5}[ \t]+(?:(?:(?:[A-Z]|Mt|St|Ft)\.|[A-Z][A-Za-z]*|\d+(?:st|nd|rd|th))[ \t]+){1,3}"
        r"(?:" + "|".join(w + "|" + w.upper() for w in STREET_WORDS) + r")\b(?![\w-])")),
    ("address", re.compile(r"(?<![A-Za-z])P\.?[ \t]?O\.?[ \t]*Box[ \t]+\d+", re.I)),
    # City, a USPS state code and a ZIP or ZIP+4, after a comma: "Austin, TX 78701".
    ("address", re.compile(
        r"(?<![A-Za-z0-9])[A-Z][A-Za-z.]*(?:[ \t][A-Z][A-Za-z.]*)*,[ \t]*(?:" + STATE_CODES + r")[ \t]+\d{5}(?:-\d{4})?(?!\d)")),
)
# A value after a password word that names no secret: a word, a mask, a template placeholder or (after PWD) a path,
# after trailing `.,;`, a closing backtick, a `)` or `]` that closes a wrapper opened before the match, and one pair of
# wrapping quotes or brackets are taken off (bare_value). Only blanks or plain prose (rest_is_prose: a function word,
# then letter words, and after a `,` `;` or and/or/but/is/are only function words) may follow it on its line: another
# word there may be the secret (`none hunter2`). Anything else is refused.
PLAIN_VALUES = frozenset(("optional", "required", "none", "null", "empty", "unset", "hidden", "redacted", "omitted"))
JS_BOOLEANS = frozenset(("!0", "!1"))  # minified `true` and `false`
# `!0` or `!1` after a password word. It is code, no value, when what follows it is code-shaped (see boolean_run_is_code).
JS_BOOLEAN_START = re.compile(r"!(?:0|1)")
# The next member of a minified run: a `,` or `;`, then a name and its `:` or `=`.
JS_RUN_NEXT = re.compile(r"[,;]\s*[\"']?[A-Za-z_$][\w$]*[\"']?\s*[:=]\s*")
# A JS keyword then `-` and a number only: code after a `case "keyup":`, not a literal value.
JS_KEYWORD_VALUE = re.compile(r"(?:return|void|typeof|throw)(?:-\d+)?")
MASK_VALUE = re.compile(r"[*•#]{3,}|[xX]{3,}")
# `<placeholder words>` has no digits. A variable reference has an ALL_CAPS name, so `$Tr0ub4dor` and `${hunter2}` refuse.
PLACEHOLDER_VALUE = re.compile(
    r"<[A-Za-z_ -]+>|\$\{[A-Z][A-Z_]*\}|\{\{[A-Z][A-Z_]*\}\}|\$[A-Z][A-Z_]*|%[A-Z][A-Z_]*%")
REST_OF_LINE = re.compile(r"[^\r\n]*")  # the text after a password value, up to its line end
# Prose after a value: a function word first, then only letter words. A digit, a symbol or a word that is no function
# word right after the value (`none hunter2`, `none, hunter2`) is not prose, and a value must not hide a secret after a
# plain word. A `,` `;` or `.` that the value takes (`none,`) never reaches the separator test below, so
# `password: none, then swordfish` passes: the rest is a function word then letter words.
PROSE_FUNCTION_WORDS = ("a", "an", "the", "for", "to", "in", "on", "at", "of", "by", "with", "from", "as", "if", "when",
                        "while", "until", "unless", "and", "or", "but", "is", "are", "since", "because", "so", "then")
PROSE_REST = re.compile(
    r"[ \t]+(?:" + "|".join(PROSE_FUNCTION_WORDS) + r")"
    r"(?:[ \t,;]+[A-Za-z][A-Za-z'-]*)*[.,;:!?]*[ \t]*", re.I)
# After a `;`, a `,` or one of these words, a word that is no function word may be a second value (`default is
# swordfish`, `none and swordfish`), so the prose is refused. Only function words may follow such a separator.
PROSE_SEPARATORS = frozenset(("and", "or", "but", "is", "are"))
PROSE_TOKEN = re.compile(r"[A-Za-z][A-Za-z'-]*|[;,]")  # one pass over the line: bounded, no nested repeat
WRAP_PAIRS = frozenset(('""', "''", "[]", "()"))  # one pair around the value is no part of it
SHELL_PATH = re.compile(r"[~/][\w./~-]*")  # path characters only: no `;`, `&`, `=` or space can hide a second keyword
SHELL_PWD = "PWD"  # the shell's working-directory variable; with a path value it is no password
NO_REPLY_NAME = re.compile(r"(?:do[-_.]?not[-_.]?|no[-_.]?)reply", re.I)  # a mailbox that names no person
PUBLIC_GIT_HOSTS = frozenset(("github.com", "gitlab.com", "bitbucket.org"))  # `git@host:` is their ssh remote, no person
# A phone in a string has a country code and separated groups, or the "(xxx) xxx-xxxx" form, or groups of 3, 3 and 4
# digits joined by one separator. A bare run of digits is never one: a PO number or a timestamp is not a phone.
PHONE_COUNTRY = re.compile(r"(?<![\w+])\+\d{1,3}[\s.\-]*\(?\d{1,4}\)?(?:[\s.\-]+\d{2,4}){1,4}(?!\d)")
PHONE_OTHER = (
    re.compile(r"(?<!\d)\(\d{3}\)\s*\d{3}[\s.\-]\d{4}(?!\d)"),
    re.compile(r"(?<!\d)\d{3}([-. ])\d{3}\1\d{4}(?!\d)"),
)
VERSION_PIN = re.compile(r"@\d+(?:\.\d+)*(?![\w.-]*[A-Za-z])")  # `@18.3.1` in a CDN address
# `logo@2x.png`: a retina image name, not an email. Only an image extension after the suffix makes it one.
RETINA_NAME = re.compile(r"@\d+x(?=\.(?:png|jpe?g|gif|webp|avif|svg|bmp|ico)\b)", re.I)
DATE_START = re.compile(r"\d{4}-\d{2}-\d{2}")
PHONE_DIGITS = (10, 11)  # a JSON number of this many digits is a phone; 13 digits is an epoch in milliseconds


class Stop(Exception):
    """The run ends with a verdict and a code, and has written nothing."""

    def __init__(self, verdict, code):
        super().__init__(verdict)
        self.code = code


def is_phone(text):
    """True when `text` holds a phone-shaped run. A country-code form with fewer than ten digits, or one that
    runs into an ISO date, is not a phone."""
    for found in PHONE_COUNTRY.finditer(text):
        whole = found.group(0)
        if sum(c.isdigit() for c in whole) >= 10 and not DATE_START.search(whole):
            return True
    return any(shape.search(text) for shape in PHONE_OTHER)


def bare_value(value):
    """`value` without trailing punctuation, a closing backtick, a `)` or `]` that closes a wrapper opened before the
    match, and one pair of wrapping quotes or brackets."""
    value = value.rstrip(".,;")
    if value[-1:] == "`":  # a code span around the value; its opening backtick is no part of the value
        value = value[:-1].rstrip(".,;")
        value = value[1:] if value[:1] == "`" else value
    if value[-1:] in (")", "]") and ("(" if value[-1] == ")" else "[") not in value:
        value = value[:-1].rstrip(".,;")
    if value[:1] + value[-1:] in WRAP_PAIRS:
        value = value[1:-1]
    return value


def boolean_run_is_code(found):
    """True when the value after a password word is a minified boolean and everything after it on the line, up to a
    closer (`}` `)` `]`) or the line end, is `,name:` / `;name=` members that each hold a boolean. A word after the
    boolean (`!0,hunter2`, `!0 hunter2`) or a member with any other value (`!0,pwd:hunter2`) may be the secret, so it is
    not code. Text after the closer is no part of this match: a later password word there is a match of its own."""
    start = JS_BOOLEAN_START.match(found.group(2))
    if not start:
        return False
    rest = found.group(2)[start.end():] + REST_OF_LINE.match(found.string, found.end(2)).group(0)
    while True:
        rest = rest.lstrip()
        if not rest.strip(".,;") or rest[0] in "})]":
            return True
        member = JS_RUN_NEXT.match(rest)
        if not member:
            return False
        rest = rest[member.end():]
        start = JS_BOOLEAN_START.match(rest)
        if not start:
            return False
        rest = rest[start.end():]


def rest_is_prose(rest):
    """True when `rest` is plain prose after a password value and holds no second value after a separator."""
    if not PROSE_REST.fullmatch(rest):
        return False
    after_separator = False
    for token in PROSE_TOKEN.findall(rest):
        token = token.lower()
        if token in PROSE_SEPARATORS or token in ";,":
            after_separator = True
        elif after_separator and token not in PROSE_FUNCTION_WORDS:
            return False
    return True


def password_is_no_secret(found):
    """True when the value after a password word is a plain word, a mask or a placeholder, or `found` is
    `PWD=<path>`, or a minified boolean run is code; otherwise nothing but blanks or plain prose follows the value."""
    if boolean_run_is_code(found):
        return True
    rest = REST_OF_LINE.match(found.string, found.end(2)).group(0)
    if rest.strip() and not rest_is_prose(rest):
        return False
    value = bare_value(found.group(2))
    if found.group(1) == SHELL_PWD and SHELL_PATH.fullmatch(value):
        return True
    return (value.lower() in PLAIN_VALUES or value in JS_BOOLEANS or bool(MASK_VALUE.fullmatch(value))
            or bool(PLACEHOLDER_VALUE.fullmatch(value)))


def email_is_no_person(found):
    """True when the address is a no-reply mailbox, or `git@<public git host>` in an ssh remote."""
    local, _, host = found.group(0).rpartition("@")
    if NO_REPLY_NAME.fullmatch(local):
        return True
    return (local == "git" and host.lower() in PUBLIC_GIT_HOSTS
            and found.string[found.end():found.end() + 1] in (":", "/"))


def long_value_is_no_secret(found):
    """True when `found` is a LONG_CREDENTIAL_VALUE match whose value lacks a letter or a digit."""
    value = found.group("value")
    return not (any(c.isdigit() for c in value) and any(c.isalpha() for c in value))


WORD_SEGMENT = re.compile(r"[a-z]+|[A-Z]+|[A-Z][a-z]+")  # one word in lower case, upper case or capitalised
LOWER_WORD = re.compile(r"[a-z]+")  # a separated part in lower case only
# Four or more consonants in a row; `y` counts as a consonant here. It finds `nstr` in `monstrous`.
CONSONANT_RUN = re.compile(r"[b-df-hj-np-tv-z]{4,}", re.I)
LOWER_RUN = re.compile(r"[b-df-hj-np-tv-z]{5,}", re.I)  # five or more consonants in a row, `y` among them
HAS_VOWEL = re.compile(r"[aeiouy]", re.I)  # one vowel, `y` among them, so `lynx` and `sync` hold one


def letters_are_words(value):
    """True when a letters-only value reads as words. Every part split on `-` or `_` (empty parts dropped) must be one
    word in one case form (lower case, upper case or capitalised), or the value is refused. Then one of two checks runs.
    Separated form: the value splits on `-` or `_` into two or more parts, none empty, all lower case
    (`tight-compact`, `page_length_limit`). It passes when every part of four or more letters holds a vowel
    (`a e i o u y`) and no part holds five or more consonants in a row (`y` counts as a consonant in the run). A part of
    one to three letters needs no vowel, so `db-connection-pool` and `btn-primary-hover` pass. It skips the vowel share.
    `kqzv_bxjw_tmrl` is refused. Any other value (one part, a mixed case, or an empty part as in `tight--compact`): at
    least 30% of its letters are vowels (`a e i o u`) and no run of four or more consonants across the joined letters.
    `REPLACE_WITH_YOUR_KEY` and `infrastructure` pass. Random single-part lower-case letters with enough vowels still pass."""
    parts = [p for p in re.split(r"[_-]", value) if p]
    letters = "".join(parts)
    if not (letters and all(WORD_SEGMENT.fullmatch(p) for p in parts)):
        return False
    separated = re.split(r"[_-]", value)
    if len(separated) > 1 and all(LOWER_WORD.fullmatch(p) for p in separated):
        # A part of 1-3 letters (`db`, `pr`, `btn`) needs no vowel.
        return all((len(p) <= 3 or HAS_VOWEL.search(p)) and not LOWER_RUN.search(p) for p in separated)
    return (sum(c in "aeiouAEIOU" for c in letters) * 10 >= len(letters) * 3
            and not CONSONANT_RUN.search(letters))


# A name made of lower-case words joined by hyphens. A part holds a digit only as a version: one letter and one or two
# digits (`automations-v3-review`). `ab12` and `abcdefgh1` read as random, so they are no part of a name.
HYPHEN_WORDS = re.compile(r"(?:[a-z]+|[a-z]\d{1,2})(?:-(?:[a-z]+|[a-z]\d{1,2}))+")
# A vendor-style key made of words: a 2 or 3 letter vendor prefix, an environment word, then a last part with a digit
# (`sk-live-ab12`, `pk-test-ab12`). It is a key shape, so the hyphen-words path must not pass it.
VENDOR_KEY = re.compile(r"[a-z]{2,3}-(?:live|test|prod|dev|stage|staging|sandbox)(?:-[a-z]+\d{0,2})*-[a-z]*\d\w*")
VALUE_END = frozenset("\"'`,;)}] \t\r\n")


def credential_is_no_secret(found):
    """True when `found` names no secret. A LONG_CREDENTIAL_VALUE match passes when its value lacks a letter or a
    digit. A match of the other `credential-name` shape passes when a `:` set a letters-only value that reads as
    words (an `=` assigns, so it never passes there), or when any separator set a whole value of lower-case words
    joined by hyphens, as a localStorage key name is."""
    if found.re is LONG_CREDENTIAL_VALUE:
        return long_value_is_no_secret(found)
    value = found.group("letters")
    if value:
        return found.group("sep") == ":" and letters_are_words(value)
    value = found.group("mixed")
    if value and JS_KEYWORD_VALUE.fullmatch(value):
        return True
    return (bool(value) and HYPHEN_WORDS.fullmatch(value) is not None
            and VENDOR_KEY.fullmatch(value) is None
            and found.string[found.end():found.end() + 1] in VALUE_END | {""}
            and letters_are_words(re.sub(r"\d", "", value)))


# A match of these shapes can still name no secret and no person. Every other shape refuses on any match.
NO_SECRET_MATCH = {"password": password_is_no_secret, "email": email_is_no_person, "credential-name": credential_is_no_secret}


def kinds_in(text):
    """The kinds of secret or personal data that `text` has the shape of, each once."""
    found = list(dict.fromkeys(  # address has three shapes: report its kind once
        name for name, shape in SECRET_SHAPES
        if any(not NO_SECRET_MATCH.get(name, lambda match: False)(m) for m in shape.finditer(text))))
    if is_phone(text):
        found.append("phone")
    return found


def plain_key(key):
    return key if re.fullmatch(r"[A-Za-z0-9_-]+", key) else json.dumps(key)


def json_kinds(text):
    """`kinds_in` for a JSON string or key. Every shape reads the raw text. Only the `email` find is dropped, when a
    version pin such as `wrangler@4.177.0` made it. Four number groups are an IP host, not a pin."""
    kinds = kinds_in(text)
    if "email" in kinds:
        unpinned = VERSION_PIN.sub(lambda pin: pin[0] if pin[0].count(".") == 3 else "@", text)
        if "email" not in kinds_in(unpinned):
            kinds.remove("email")
    return kinds


def scan(node, path, out):
    """Append (path, kind) to `out` for each string value, each key and each phone-length integer of the parsed JSON
    `node`. The path of a find in a key names that key as <redacted>, so a find's line never holds its value."""
    if isinstance(node, str):
        out.extend((path, kind) for kind in json_kinds(node))
    elif isinstance(node, int) and not isinstance(node, bool):
        if len(str(abs(node))) in PHONE_DIGITS:
            out.append((path, "phone"))
    elif isinstance(node, list):
        for number, child in enumerate(node):
            scan(child, "%s[%d]" % (path, number), out)
    elif isinstance(node, dict):
        for key, child in node.items():
            hit = json_kinds(key)
            here = "%s.%s" % (path, "<redacted>" if hit else plain_key(key))
            out.extend((here, kind) for kind in hit)
            scan(child, here, out)


def canonical(data):
    """The text a copy holds for `data`: sorted keys, two-space indent, a final newline."""
    return json.dumps(data, sort_keys=True, indent=2) + "\n"


def script_safe(text):
    """JSON `text` with each `<` written as the escape \\u003c, so it pastes into a <script> block as is: no value can
    close the script, and the text parses to the same values. A `<` in JSON text sits only inside a string."""
    return text.replace("<", "\\u003c")


def load_json(path, label):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError) as err:
        raise Stop("unknown - %s is not one JSON doc (%s)" % (label, type(err).__name__), UNKNOWN)


def docs_in(folder, label):
    """{doc_id: parsed JSON} of the `<doc_id>.json` files in `folder`. Anything but the marker is unknown: a doc that
    is skipped would go missing from the copy's update, and in a non-waiting collection it would be deleted."""
    found = {}
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        if name == MARKER and os.path.isfile(path):
            continue
        if not (os.path.isfile(path) and name.endswith(".json") and len(name) > len(".json")):
            raise Stop("unknown - %s/%s is not a <doc_id>.json file" % (label, name), UNKNOWN)
        found[name[:-len(".json")]] = load_json(path, "%s/%s" % (label, name))
    return found


def store_docs(folder, collection):
    """{doc_id: data} of one collection of a `waiting` folder on the record branch: bare docs at
    <collection>/<doc id>.json, with no marker. The one loader of stale_pages --store and roadmap build --items-from. git
    keeps no empty folder, so a missing collection is empty. A store folder always holds meta/page.json, so a folder
    without it is not a store: that, a missing folder, or a doc that is not one JSON object is unknown."""
    if not os.path.isdir(folder):
        raise Stop("unknown - %s is not a folder" % folder, UNKNOWN)
    mark = os.path.join(folder, "meta", "page.json")
    if not os.path.isfile(mark):
        raise Stop("unknown - %s is missing, so %s is not a `waiting` folder" % (mark, folder), UNKNOWN)
    path = os.path.join(folder, collection)
    if not os.path.lexists(path):
        return {}
    try:
        found = docs_in(path, collection)
    except OSError as err:
        raise Stop("unknown - %s cannot be read (%s)" % (collection, type(err).__name__), UNKNOWN)
    for doc_id, data in found.items():
        if not isinstance(data, dict):
            raise Stop("unknown - %s/%s.json is not a JSON object" % (collection, doc_id), UNKNOWN)
    return found


def read_page(page_path):
    """(bytes, text) of the page at `page_path`. The bytes are what lands in the copy; the text is what is scanned."""
    try:
        with open(page_path, "rb") as handle:
            raw = handle.read()
        return raw, raw.decode("utf-8")
    except (OSError, UnicodeDecodeError) as err:
        raise Stop("unknown - the page cannot be read (%s)" % type(err).__name__, UNKNOWN)


def design_data(text):
    """The parsed JSON of the one designData block in the page `text`."""
    try:
        start, end = splice.design_span(text, "the page")
    except SystemExit as err:
        raise Stop("unknown - %s" % str(err).replace(", so nothing was written.", ""), UNKNOWN)
    element = text[start:end]
    body = element[element.index(">") + 1:element.rindex("</")]
    try:
        return json.loads(body)
    except ValueError:
        raise Stop("unknown - the page's designData block is not JSON", UNKNOWN)


def supporting_files(folder):
    """{relative path: bytes} of each file under `folder`, a page's supporting files; {} when there is none."""
    found = {}
    for here, _dirs, names in os.walk(folder):
        for name in names:
            with open(os.path.join(here, name), "rb") as handle:
                found[os.path.relpath(os.path.join(here, name), folder).replace(os.sep, "/")] = handle.read()
    return found


def page_kinds(text):
    """`kinds_in` for page text, a supporting file or its name: a version pin such as `react@18.3.1` and a retina
    image name are not emails."""
    return kinds_in(RETINA_NAME.sub("@", VERSION_PIN.sub("@", text)))


def scan_text(label, text, finds):
    """Append (label, "$", kind) to `finds` for each kind of find in `text`, a page or a supporting text file."""
    finds.extend((label, "$", kind) for kind in page_kinds(text))


def file_text(raw):
    """The text of a supporting file to scan: UTF-8, else latin-1 (so a cp1252 note is read). None for a binary
    file: one with a NUL byte, whatever its name, so a text file under an image or font name is scanned."""
    if b"\0" in raw:
        return None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def refuse(finds, prefix=""):
    for label, path, kind in finds:
        print("%s%s %s %s" % (prefix, label, path, kind))
    raise Stop("refused - %d find(s)" % len(finds), REFUSED)


def existing(out, collections=COLLECTIONS):
    """{relative path: bytes} of each doc file the copy holds in a folder of `collections`."""
    found = {}
    for name in collections:
        folder = os.path.join(out, name)
        if os.path.isdir(folder):
            for file in os.listdir(folder):
                if file.endswith(".json"):
                    with open(os.path.join(folder, file), "rb") as handle:
                        found["%s/%s" % (name, file)] = handle.read()
    return found


def fetched_docs(fetched, collections):
    """{collection: {doc id: data}} read from the fetched folder; Stop (unknown) when a folder or its marker is missing."""
    docs = {}
    for name in collections:
        folder = os.path.join(fetched, name)
        if not os.path.isdir(folder):
            raise Stop("unknown - the fetched folder has no %s folder" % name, UNKNOWN)
        if not os.path.isfile(os.path.join(folder, MARKER)):
            raise Stop("unknown - %s has no %s marker, so the fetch may have stopped early" % (name, MARKER), UNKNOWN)
        docs[name] = docs_in(folder, name)
    return docs


def picture_checks(page, docs):
    """([held item lines], the `checks unknown: <why>` line or None) for the fetched docs against the page file `page`."""
    held, why = page_check.check_items(page, docs["items"], docs.get("answers", {}))
    return ["held item %s: %s" % (n, sentence) for n, sentence in held], ("checks unknown: " + why) if why else None


def is_closed(data):
    return isinstance(data, dict) and data.get("status") == "closed"


def read_by_owner(data):
    """True when the owner marked the item's line read and triage has not replied since, as page.html `isRead` reads it."""
    from stale_pages import parse_utc  # the one home of reading a store time; lazy, as stale_pages imports this module
    read, replied = parse_utc(data.get("dismissed")), parse_utc(data.get("replied"))
    return read is not None and not (replied is not None and replied > read)


def tied_to(gone, answers):
    """(answer ids, receipt ids) that go with the item ids in `gone`. An answer goes when its doc id or its `item` field
    is a gone item; a receipt goes when its doc id is a gone item or a gone answer. A park doc names no item and stays."""
    answer_ids = {doc_id for doc_id, data in answers.items()
                  if doc_id in gone or (isinstance(data, dict) and isinstance(data.get("item"), str) and data["item"] in gone)}
    return answer_ids, set(gone) | answer_ids


def gone_labels(collections, gone, answers):
    """The `<collection>/<id>.json` labels of the items in `gone` and of their answers and receipts."""
    if ITEMS not in collections:
        return set()
    answer_ids, receipt_ids = tied_to(gone, answers)
    labels = {"%s/%s.json" % (ITEMS, doc_id) for doc_id in gone}
    labels |= {"%s/%s.json" % (ANSWERS, doc_id) for doc_id in answer_ids if ANSWERS in collections}
    labels |= {"%s/%s.json" % (RECEIPTS, doc_id) for doc_id in receipt_ids if RECEIPTS in collections}
    return labels


def parsed(raw):
    """The JSON of a copy file's bytes, or {} when it is not JSON: a doc that cannot be read is never read as closed."""
    try:
        return json.loads(raw.decode("utf-8"))
    except ValueError:
        return {}


def read_sightings(out, doc_id):
    """The account labels whose latest export held item `doc_id` open, from `sightings/<doc_id>.json`; [] when there is
    no file. None when the file is not `{"open": [label, ...]}`: unknown, never "no account holds it open"."""
    path = os.path.join(out, SIGHTINGS, doc_id + ".json")
    if not os.path.isfile(path):
        return []
    with open(path, "rb") as handle:
        found = parsed(handle.read())
    labels = found.get("open") if isinstance(found, dict) else None
    if not (isinstance(labels, list) and all(isinstance(label, str) for label in labels)):
        return None
    return labels


def open_sightings(collections, docs, have, out, account):
    """{item id: sorted labels whose latest export holds it open}, after this export, for each item of the copy or the
    fetch, or None for an item whose sightings file is unreadable. None without --account, when no sighting is recorded.
    A fetch that holds the item open adds this account's label, and one that holds it closed drops it. A fetch that lacks
    the item keeps the label: absence is no closed sighting."""
    if ITEMS not in collections or not account:
        return None
    held = {label[len(ITEMS) + 1:-len(".json")] for label in have if label.startswith(ITEMS + "/")}
    found = {}
    for doc_id in held | set(docs[ITEMS]):
        data = docs[ITEMS].get(doc_id)
        recorded = read_sightings(out, doc_id)
        if recorded is None:
            found[doc_id] = None
            continue
        labels = set(recorded)
        if data is not None:
            (labels.discard if is_closed(data) else labels.add)(account)
        found[doc_id] = sorted(labels)
    return found


def closed_sightings(collections, docs, have, sightings):
    """(item ids to delete, closed item ids the copy does not hold and will not copy, ruling ids whose copy row is kept
    as it is because the fetched closed row lacks the copy's `arbiter: true`). Every account's page shares one
    copy. An item is deleted only by an export with --account (`sightings` not None) that fetches it closed, when the
    copy item is already marked closed by an earlier export and no account's latest export holds it open. An item waits
    while the page holds an answer tied to it. An arbiter ruling is never deleted, and a new one is copied. Another
    closed item the copy does not hold is copied only while the page holds its answer. An item the fetch does not hold is never deleted."""
    if ITEMS not in collections:
        return set(), set(), set()
    gone, unseen, rulings = set(), set(), set()
    page_answers = docs.get(ANSWERS, {})
    for doc_id, data in docs[ITEMS].items():
        label = "%s/%s.json" % (ITEMS, doc_id)
        if not is_closed(data):
            continue
        answered = bool(tied_to({doc_id}, page_answers)[0])
        if label not in have:
            if not answered and data.get("arbiter") is not True:  # a new ruling is copied: rebuild restores it
                unseen.add(doc_id)
        else:
            kept = parsed(have[label])
            # An explicit `arbiter: false` (an overturn) ends the ruling; a row with no flag keeps the copy's ruling.
            kept_ruling = "arbiter" not in data and isinstance(kept, dict) and kept.get("arbiter") is True
            ruling = data.get("arbiter") is True or kept_ruling
            if kept_ruling:
                rulings.add(doc_id)  # a closed row with no flag never overwrites the copy's ruling
            was_ruling = isinstance(kept, dict) and kept.get("arbiter") is True  # an overturn marks it plain closed first
            if (sightings is not None and sightings.get(doc_id) == [] and not answered and not ruling and not was_ruling
                    and is_closed(kept)):
                gone.add(doc_id)
    return gone, unseen, rulings


def copy_answers(have):
    """{doc id: data} of the answers the copy holds, read from `existing`'s bytes."""
    return {label[len(ANSWERS) + 1:-len(".json")]: parsed(raw) for label, raw in have.items() if label.startswith(ANSWERS + "/")}


def withdrawn_labels(docs, have):
    """The labels of the answers the copy holds that the fetch lists no more while it lists their item open, and only
    when the fetched `meta/page` holds `hosted: true`: two accounts each hold a copy of the page, so a missing answer is
    otherwise no proof that he took it back. An answer names its item by its `item` field, else by its doc id."""
    found = set()
    page = docs.get("meta", {}).get("page")
    if not isinstance(page, dict) or page.get("hosted") is not True:
        return found
    for doc_id, data in copy_answers(have).items():
        named = data.get("item") if isinstance(data, dict) else None
        item = docs[ITEMS].get(named if isinstance(named, str) else doc_id)
        if doc_id not in docs[ANSWERS] and item is not None and not is_closed(item):
            found.add("%s/%s.json" % (ANSWERS, doc_id))
    return found


def check_lacks(collections):
    """The collections of `collections` that the picture check needs and that are missing (items, answers), in that order."""
    return [name for name in CHECK_COLLECTIONS if name not in collections]


def node_missing(unknown):
    """True when `export`'s `checks unknown` line says node is missing, so no picture was checked."""
    return bool(unknown) and unknown.startswith("checks unknown: " + page_check.NODE_MISSING)


def export(fetched, out, page, allow_empty, collections=COLLECTIONS, prefix="", design=True, files=None, account=None,
           docs=None):
    """(verdict, `checks unknown` line or None, held item lines). The picture check runs after the copy is written, on the
    waiting page's own export only (`design`), and never on a refused or unknown run. `docs`, as fetched_docs returns
    them, replaces the read of the `fetched` folder."""
    if docs is None:
        docs = fetched_docs(fetched, collections)

    have = existing(out, collections)
    for name in collections:
        kept = [label for label in have if label.startswith(name + "/")]
        if not docs[name] and kept and name not in allow_empty:
            raise Stop("unknown - %s is empty but the copy holds %d doc(s) of it; pass --allow-empty %s if it emptied"
                       % (name, len(kept), name), UNKNOWN)

    # The closed rules are the waiting page's, never another role's `items`, and need --account: the writer passes it
    # only for the waiting page's export. Without it the export copies a closed item as it always did.
    rules = collections if design and account else ()
    sightings = open_sightings(rules, docs, have, out, account)
    gone, unseen, rulings = closed_sightings(rules, docs, have, sightings)
    for doc_id, labels in sorted((sightings or {}).items()):
        if labels is None:
            print("%ssightings unknown: %s/%s.json is not readable; its item is not deleted" % (prefix, SIGHTINGS, doc_id))
    drop = gone_labels(collections, gone, dict(copy_answers(have), **docs.get(ANSWERS, {})))
    if design and ITEMS in collections and ANSWERS in collections:
        drop |= withdrawn_labels(docs, have)
    skip = gone_labels(collections, unseen, docs.get(ANSWERS, {}))  # closed and never copied: write none of it

    want = {}
    finds = []
    for name in collections:
        for doc_id, data in docs[name].items():
            if "%s/%s.json" % (name, doc_id) in drop or "%s/%s.json" % (name, doc_id) in skip \
                    or (name == ITEMS and doc_id in rulings):
                continue
            hits = [("$id", kind) for kind in kinds_in(doc_id)]
            label = "%s/%s.json" % (name, "<redacted>" if hits else doc_id)
            scan(data, "$", hits)
            finds.extend((label, path, kind) for path, kind in hits)
            want["%s/%s.json" % (name, doc_id)] = canonical(data).encode("utf-8")
    for doc_id, labels in sorted((sightings or {}).items()):
        if labels is not None and doc_id not in gone and doc_id not in unseen:
            want["%s/%s.json" % (SIGHTINGS, doc_id)] = canonical({"open": labels}).encode("utf-8")
    if page:
        raw, text = read_page(page)
        label = "%s/%s" % (PAGE_FOLDER, PAGE_FILE)
        if design:
            data = design_data(text)
            found = []
            scan(data, "$", found)
            finds.extend(("%s/%s" % (PAGE_FOLDER, DESIGN_FILE), path, kind) for path, kind in found)
            want["%s/%s" % (PAGE_FOLDER, DESIGN_FILE)] = canonical(data).encode("utf-8")
        scan_text(label, text, finds)
        want[label] = raw
    for rel, raw in (files or {}).items():
        text = file_text(raw)
        name_kinds = page_kinds(rel)
        label = "%s/%s/%s" % (PAGE_FOLDER, FILES_FOLDER, "<redacted>" if name_kinds else rel)
        finds.extend((label, "$name", kind) for kind in name_kinds)
        if text is not None:
            scan_text(label, text, finds)
        want["%s/%s/%s" % (PAGE_FOLDER, FILES_FOLDER, rel)] = raw
    if finds:
        refuse(finds, prefix)  # before any write, so a refused run leaves the copy as it was

    changed = 0
    for label, raw in want.items():
        target = os.path.join(out, *label.split("/"))
        if label in have:
            old = have[label]
        elif os.path.isfile(target):  # the page and its files are not in a collection folder
            with open(target, "rb") as handle:
                old = handle.read()
        else:
            old = None
        if old != raw:
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "wb") as handle:
                handle.write(raw)
            changed += 1
    deleted = 0
    doomed = {label for label in have if label not in want and (label in drop or label.split("/")[0] not in KEEP_UNFETCHED)}
    doomed |= {"%s/%s.json" % (SIGHTINGS, doc_id) for doc_id in gone
               if os.path.isfile(os.path.join(out, SIGHTINGS, doc_id + ".json"))}
    for label in sorted(doomed):
        os.remove(os.path.join(out, *label.split("/")))
        print("%sdeleted %s" % (prefix, label))  # the session lists each deleted key in its DELETE commit
        deleted += 1
    changed += deleted
    unknown, held = None, []
    lacking = check_lacks(collections) if design else []
    if lacking:  # the check needs both: with no answers it would hold an item the page draws as answered
        unknown = "checks unknown: collections lack " + ", ".join(lacking)
    elif design:
        if page:
            held, unknown = picture_checks(page, docs)
        elif page_check.pictured_items(docs["items"])[0]:  # a pictured item and no page: the check cannot run
            unknown = "checks unknown: no page file"
    verdict = changed_verdict(changed, deleted) if changed else "same"
    return verdict, unknown, held


def export_all(root, fetched, worktree, allow_empty, account=None, commit=True):
    """Export each registry artifact of the repo at `root`; print one line per artifact; the exit code."""
    sys.path.insert(0, os.path.join(HERE, "..", "..", "lint"))
    sys.path.insert(1, os.path.join(os.path.expanduser("~"), ".claude", "lint"))
    import layout  # --all mode only: a single export and the rebuild run with no lint/ beside them
    try:
        entries = layout.artifacts(root)
    except layout.LayoutError as err:
        raise Stop("unknown - the artifacts registry cannot be read: %s" % err, UNKNOWN)
    if not entries:
        raise Stop("unknown - %s has no artifacts registry entry to export" % root, UNKNOWN)
    if account is not None and not any(layout.link_for_account(entry["links"], account) is not None for entry in entries):
        # a mistyped or empty label would otherwise skip every entry and still exit 0, which reads as a clean copy
        raise Stop("unknown - --account %r matches no link of any registry entry, so nothing was exported" % account, UNKNOWN)
    worst, held_any, unchecked = 0, False, False
    exported, viewed, fetches = [], [], set()
    late = []  # the page copy's `same` lines: that verdict is known only after the commit (status_verdict)

    def say(name, unknown, verdict, held):
        if unknown:  # before the verdict, so the verdict stays the last line of the artifact
            print("%s: %s" % (name, unknown))
        print("%s: %s" % (name, verdict))
        for line in held:
            print("%s: %s" % (name, line))

    for entry in entries:
        name = entry["id"]
        if entry["export"] is False:  # held in the registry, never exported: no folder needed, nothing written
            print("%s: skipped - no export" % name)
            continue
        if account is not None and layout.link_for_account(entry["links"], account) is None:
            # no link for this account, so this session cannot read the page: no folder needed
            print("%s: skipped - no link for account %s; rebuild it from git and add the link" % (name, account))
            continue
        folder = os.path.join(fetched, name)
        page = os.path.join(folder, PAGE_FILE)
        files = os.path.join(folder, FILES_FOLDER)
        try:
            if not os.path.isdir(folder):
                raise Stop("unknown - the fetched folder has no %s folder" % name, UNKNOWN)
            if not entry["collections"] and not os.path.isfile(page):  # a page-only entry has nothing else to export, so "same" would hide a failed fetch
                raise Stop("unknown - the fetched folder has no %s, and this page-only entry exports nothing else" % PAGE_FILE, UNKNOWN)
            out = os.path.join(worktree, *entry["export"].split("/"))
            if in_checkout(out):
                check_record_branch(out, first=True, fetches=fetches)  # before any write
                if entry["role"] == layout.WAITING_ROLE:
                    refuse_switched(out)
            verdict, unknown, held = export(folder, out,
                             page if os.path.isfile(page) else None, allow_empty, tuple(entry["collections"]), "%s: " % name,
                             entry["role"] == layout.WAITING_ROLE, supporting_files(files) if os.path.isdir(files) else None,
                             account if entry["role"] == layout.WAITING_ROLE else None)  # sightings are the waiting page's
            code = UNKNOWN if entry["role"] == layout.WAITING_ROLE and check_lacks(entry["collections"]) else 0
            if node_missing(unknown):
                code, unchecked = UNKNOWN, True
            if commit:
                verdict = leftover_verdict(verdict, out)
            exported.append(out)  # a `same` one too: commit_copies skips a clean copy
            if entry["role"] == layout.WAITING_ROLE:
                viewed.append(out)
        except Stop as stop:
            verdict, unknown, held, code = str(stop), None, [], stop.code
        except Exception as err:  # one artifact's crash must not hide the verdict of the others
            verdict, unknown, held, code = "unknown - the run crashed (%s)" % type(err).__name__, None, [], CRASH
        if commit and entry["role"] == layout.WAITING_ROLE and verdict == "same":
            late.append((name, unknown, verdict, held))
        else:
            say(name, unknown, verdict, held)
        held_any = held_any or bool(held)
        worst = max(worst, code)
    if commit:
        committed, unpushed = commit_copies(exported, unchecked, viewed)
        if not committed and not unchecked:  # unchecked already exits 2
            worst = max(worst, CRASH)
        for name, unknown, verdict, held in late:
            say(name, unknown, status_verdict(verdict, unpushed), held)
    return worst or (HELD if held_any else 0)  # a held item is 4 only when nothing worse (1, 2 or 3) happened


def check_only(fetched, page):
    """--check: the export's picture checks on the fetched items and the page file; nothing is written. The exit code."""
    read_page(page)  # a page that is not one readable file is unknown, as in an export
    held, unknown = picture_checks(page, fetched_docs(fetched, CHECK_COLLECTIONS))
    for line in held:
        print(line)
    if unknown:
        print(unknown)
    if held:
        return HELD
    if unknown:
        return CRASH  # exit 3: the checks could not run
    print("checks pass")
    return 0


def check_batch(fetched, batches):
    """--check --batches: each card of the batch files that the fetched items folder lacks; writes nothing. The exit code."""
    if not os.path.isdir(batches):
        raise Stop("unknown - the batch folder %s is missing" % batches, UNKNOWN)
    cards = {}
    for name in sorted(os.listdir(batches)):
        if not (name.startswith("batch-") and name.endswith(".json")):
            continue
        entries = load_json(os.path.join(batches, name), name)
        if not (isinstance(entries, list) and all(isinstance(e, dict) for e in entries)):
            raise Stop("unknown - %s is not a list of entries" % name, UNKNOWN)
        for entry in entries:
            if entry.get("op") == "set" and entry.get("collection") == ITEMS:
                doc_id, data = entry.get("doc_id"), entry.get("data")
                if not (isinstance(doc_id, str) and isinstance(data, dict)):
                    raise Stop("unknown - %s holds a card with no doc_id or data" % name, UNKNOWN)
                cards[doc_id] = data.get("n", "?")
    if not cards:
        raise Stop("unknown - %s holds no card in a batch-*.json file" % batches, UNKNOWN)
    on_page = fetched_docs(fetched, (ITEMS,))[ITEMS]
    lacking = [doc_id for doc_id in cards if doc_id not in on_page]
    for doc_id in lacking:
        print("lacks %s n=%s" % (doc_id, cards[doc_id]))
    if lacking:
        return HELD
    print("batch on page")
    return 0


def entry_bytes(entry):
    """The bytes `entry` takes inside a batch file, which is `canonical` of a list: two-space indent on each line."""
    text = json.dumps(entry, sort_keys=True, indent=2)
    return len(text) + 2 + 2 * text.count("\n")  # ensure_ascii is on, so a character is a byte


def batch_bytes(count, entries_total):
    """A batch file's size: "[\\n", the entries joined by ",\\n", "\\n]" and the final newline."""
    return 3 + 2 * count + entries_total


def read_copy(waiting, collections, page_rules=True):
    """The `set` entries of each doc in the copy `waiting`, in sorted folder then doc_id order. `page/` is no doc. With
    `page_rules` (the waiting page's copy, no --collections), `sightings/`, `view.json` and `status.json` are no docs either, and a closed
    item the owner read that is no arbiter ruling is left out with its answer and receipt."""
    entries = []
    if os.path.isdir(waiting):
        for name in sorted(os.listdir(waiting)):
            folder = os.path.join(waiting, name)
            if name == PAGE_FOLDER or (name in (SIGHTINGS, VIEW_FILE, STATUS_FILE) and page_rules):
                continue
            if name not in collections or not os.path.isdir(folder):
                raise Stop("unknown - %s/%s is neither a collection folder nor %s/" % (waiting, name, PAGE_FOLDER), UNKNOWN)
            for doc_id, data in docs_in(folder, name).items():
                entries.append({"op": "set", "collection": name, "doc_id": doc_id, "data": data})
    if page_rules and ITEMS in collections:  # a closed item the owner read stays off the page; a ruling is never read away
        gone = {e["doc_id"] for e in entries if e["collection"] == ITEMS and is_closed(e["data"])
                and e["data"].get("arbiter") is not True and read_by_owner(e["data"])}
        answers = {e["doc_id"]: e["data"] for e in entries if e["collection"] == ANSWERS}
        drop = gone_labels(collections, gone, answers)
        entries = [e for e in entries if "%s/%s.json" % (e["collection"], e["doc_id"]) not in drop]
    if not entries:
        raise Stop("unknown - %s holds no docs" % waiting, UNKNOWN)
    return entries


def write_batches(entries, batches):
    """Split `entries` into batch-NNN.json files under `batches`: at most BATCH_SIZE entries and under BATCH_BYTES each.
    A doc over the cap is unknown, and nothing is written. The one home of the split, for --rebuild and --merge."""
    pieces, piece, total = [], [], 0
    for entry in entries:
        size = entry_bytes(entry)
        if batch_bytes(1, size) >= BATCH_BYTES:
            raise Stop("unknown - %s/%s is over the %d byte batch cap" % (entry["collection"], entry["doc_id"], BATCH_BYTES), UNKNOWN)
        if piece and (len(piece) == BATCH_SIZE or batch_bytes(len(piece) + 1, total + size) >= BATCH_BYTES):
            pieces.append(piece)
            piece, total = [], 0
        piece.append(entry)
        total += size
    pieces.append(piece)

    os.makedirs(batches, exist_ok=True)
    for number, piece in enumerate(pieces, 1):
        with open(os.path.join(batches, "batch-%03d.json" % number), "w", encoding="utf-8", newline="") as handle:
            handle.write(canonical(piece))
    return len(pieces)


def checkout_root(folder):
    """The nearest of `folder` and its parents that holds a `.git` entry, a folder or a file, else None. The file system
    decides, never git's own error text: a checkout whose git data is damaged is still a checkout."""
    here = os.path.abspath(folder)
    while True:
        if os.path.lexists(os.path.join(here, ".git")):
            return here
        parent = os.path.dirname(here)
        if parent == here:
            return None
        here = parent


def in_checkout(folder):
    """True when `folder` or a parent holds a `.git` entry (checkout_root)."""
    return checkout_root(folder) is not None


def git_run(top, *args):
    """One finished git call in `top`. A git that cannot start is unknown. No time bound: a hang is the hang stop's to
    end (decision hang-stop), and no limits row fits a git call."""
    import _nowindow  # the one home of a no-window child start (hooks/_nowindow.py); page_check put hooks/ on the path
    try:
        return _nowindow.run(["git", "-C", top] + list(args), capture_output=True, text=True)
    except OSError as err:
        raise Stop("unknown - git %s did not run (%s)" % (args[0], type(err).__name__), UNKNOWN)


def git_out(top, *args):
    """(code, stdout) of one git call in `top`."""
    run = git_run(top, *args)
    return run.returncode, run.stdout.strip()


def place_in_checkout(copy):
    """(checkout top, the folder's path in it) for a copy folder that may not exist yet, as before a first export."""
    base = os.path.abspath(copy)
    while not os.path.isdir(base):
        base = os.path.dirname(base)
    code, top = git_out(base, "rev-parse", "--show-toplevel")
    if code != 0 or not top:
        raise Stop("unknown - git could not place the copy folder %s in a checkout. Run the same rev-parse by hand and read "
                   "its error" % copy, UNKNOWN)
    code, prefix = git_out(base, "rev-parse", "--show-prefix")
    if code != 0:
        raise Stop("unknown - git could not place the copy folder in its checkout", UNKNOWN)
    rest = os.path.relpath(os.path.abspath(copy), base).replace(os.sep, "/")
    return top, os.path.normpath(prefix + rest).replace(os.sep, "/")


def record_branch_of(top):
    """The record branch name: the repo's extras key through lint/layout.py, found beside this script or in ~/.claude.
    Unknown when layout.py cannot be loaded or the key is no branch name: no default is guessed."""
    lint_on_path()
    try:
        import layout
    except ImportError:
        raise Stop("unknown - lint/layout.py is not beside this script or in ~/.claude/lint, so the record branch name "
                   "cannot be read. Run the script from a full checkout of claude-settings or an installed ~/.claude", UNKNOWN)
    try:
        return layout.record_branch(top)
    except layout.LayoutError as err:
        raise Stop("unknown - the record branch name cannot be read: %s" % err, UNKNOWN)


def holds_commit(top, commit):
    """True when HEAD of the checkout `top` holds `commit`. A failed read is False."""
    return git_out(top, "merge-base", "--is-ancestor", commit, "HEAD")[0] == 0


def check_record_branch(copy, first=False, fetches=None):
    """For a copy folder: Stop (unknown) unless it is in a git checkout and the record branch fetches from origin, and the copy's
    commit (the last one that changed the folder) is the branch tip or an ancestor of it with no newer change to the
    folder on the tip. Every failed git read stops: a read that could not run is never clear. A copy with no `.git` entry
    in its folder or a parent is in no checkout and stops (unknown) before any git runs: it has no commit to check, so a
    rebuild or merge from it could set older answers over newer ones on the page (decision waiting-data-in-repo).
    `first`, an export: a folder with no commit passes when HEAD holds the tip, so the tip has no copy to overwrite.
    `fetches` names the (checkout, branch) pairs this run already fetched, so --all fetches once."""
    if not in_checkout(copy):
        raise Stop("unknown - the copy folder %s sits in no git checkout, so nothing shows it is the record branch's copy "
                   "(decision waiting-data-in-repo). Check out the record branch in its own worktree and run on the copy "
                   "folder there" % copy, UNKNOWN)
    top, where = place_in_checkout(copy)
    branch = record_branch_of(top)
    ref = "refs/remotes/origin/" + branch
    if fetches is None or (top, branch) not in fetches:
        code, _ = git_out(top, "fetch", "--quiet", "origin", "+refs/heads/%s:%s" % (branch, ref))
        if code != 0:
            raise Stop("unknown - git could not fetch the record branch %s from origin. Run the same fetch by hand and read "
                       "its error" % branch, UNKNOWN)
        if fetches is not None:
            fetches.add((top, branch))
    code, tip = git_out(top, "rev-parse", "--verify", "--quiet", ref + "^{commit}")
    if code != 0 or not tip:
        raise Stop("unknown - origin has no record branch %s. Push the record branch to origin, then run again" % branch, UNKNOWN)
    code, mine = git_out(top, "log", "-1", "--format=%H", "HEAD", "--", where)
    if code != 0:
        raise Stop("unknown - git could not read the copy's commit", UNKNOWN)
    if not mine and first:
        if not holds_commit(top, tip):
            raise Stop("unknown - the copy folder %s holds no commit, and HEAD does not hold the tip of the record branch %s. "
                       "Move the worktree of that branch to its tip, then run again" % (copy, branch), UNKNOWN)
        return
    if not mine:
        raise Stop("unknown - the copy folder %s holds no commit. Commit and push it to the record branch %s, then run again"
                   % (copy, branch), UNKNOWN)
    code, _ = git_out(top, "merge-base", "--is-ancestor", mine, tip)
    if code == 1:
        raise Stop("unknown - the copy's commit %s is not on the record branch %s. Push the commit to %s, or run on a "
                   "worktree of that branch" % (mine[:10], branch, branch), UNKNOWN)
    if code != 0:
        raise Stop("unknown - git could not tell whether the copy's commit is on the record branch %s" % branch, UNKNOWN)
    code, newer = git_out(top, "diff", "--name-only", mine, tip, "--", where)
    if code != 0:
        raise Stop("unknown - git could not read what the record branch changed after the copy's commit", UNKNOWN)
    if newer:
        raise Stop("unknown - the record branch %s changed the copy after commit %s (%d file(s), first %s). Move the "
                   "worktree to the branch tip, then run again" % (branch, mine[:10], len(newer.splitlines()),
                                                                   newer.splitlines()[0]), UNKNOWN)


def refuse_switched(copy):
    """Stop (refused) when the waiting copy `copy` sits in a checkout of a repo whose origin page mark, which the record
    branch check just fetched, holds a boolean `hosted`. Only the default record branch can hold it. A mark that cannot
    be read is unknown: the repo may have switched."""
    top = checkout_root(copy)
    if top is None:
        return
    branch = record_branch_of(top)
    import layout  # record_branch_of loaded it
    try:
        mark = layout.read_mark(top) if branch == layout.DEFAULT_RECORD_BRANCH else None
    except layout.UnreadMark as err:
        raise Stop("unknown - the page mark on origin's %s %s" % (branch, err), UNKNOWN)
    if mark is True:
        raise Stop("refused - the page mark on origin's %s says hosted: git is this page's store now, so no export of the "
                   "old claude.ai page may write over it. Write the store with store_write.py" % branch, REFUSED)
    if mark is False:
        raise Stop("refused - the page mark on origin's %s holds `hosted: false`, the way back: the export that keeps git's "
                   "newer answers is not built, so nothing is written (docs/plans/switch-this-repo-page.md)" % branch, REFUSED)


def uncommitted(top, where):
    """The `git status` lines of the files under `where` that no commit holds. A failed read is unknown."""
    # git_out strips its text, which would eat the leading space of a first line such as ` M path`: read the raw text
    run = git_run(top, "status", "--porcelain", "--untracked-files=all", "--no-renames", "--", where)
    if run.returncode != 0:
        raise Stop("unknown - git could not read the status of %s. Commit the copy by hand" % where, UNKNOWN)
    return run.stdout.splitlines()


def changed_verdict(changed, deleted):
    return "changed %d" % changed + (" deleted %d" % deleted if deleted else "")


def leftover_verdict(verdict, folder):
    """`verdict`, but `changed` for a `same` copy that an earlier run left uncommitted: a `same` line reads as exported
    (hooks/feedback_guard.py), and what this run commits is not pushed."""
    if verdict != "same" or not in_checkout(folder):
        return verdict
    top, where = place_in_checkout(folder)
    no_docs = {"%s/%s" % (where, name) for name in (VIEW_FILE, STATUS_FILE)}  # committed, but they add no count
    found = [line for line in uncommitted(top, where) if line[3:] not in no_docs]
    if not found:
        return verdict
    return changed_verdict(len(found), sum("D" in line.split()[0] for line in found))


def view_change(folder):
    """(path, bytes) of the view the copy `folder` should hold, or None when the file already holds those bytes."""
    import view  # not at the top: view.py imports this file, and a run of this file as a script is a second copy of it
    try:
        data = view.build_view(folder)
    except view.ViewError as err:
        raise Stop("unknown - the view cannot be built (%s)" % err, UNKNOWN)
    path = os.path.join(folder, VIEW_FILE)
    try:
        with open(path, "rb") as handle:
            if handle.read() == data:
                return None
    except OSError:
        pass
    return path, data


def session_transcript():
    """This session's transcript file, "" when none can be read, as with no hooks/ beside this script."""
    try:
        import session_lists  # lazy: only an export reads a transcript
        return session_lists.transcript_path()
    except ImportError:
        return ""


def session_set(out, page):
    """(session_lists.ListSet, commit note) for a --from-session export into `out`, whose checkout passed the record
    branch check. Stop when the session's lists are no whole, current set of the registered page, or when the file
    `page` is not that page as the session last read it."""
    top, where = place_in_checkout(out)
    try:
        import session_lists
        found = session_lists.read_set(top, COLLECTIONS)
        if hashlib.sha256(read_page(page)[0]).hexdigest() != session_lists.page_read(found.page):
            raise Stop("refused - --page is not the file of this session's newest read of the page: %s"
                       % session_lists.READ_AGAIN, REFUSED)
    except ImportError as err:
        raise Stop("unknown - the session's lists cannot be read (%s): run the script from a full checkout of "
                   "claude-settings or an installed ~/.claude" % err, UNKNOWN)
    except session_lists.NoSet as err:
        raise Stop(str(err), REFUSED if str(err).startswith("refused") else UNKNOWN)
    note = "Page-set: " + found.digest
    code, last = git_out(top, "log", "-1", "--format=%ct%n%B", "HEAD", "--", where)
    if code != 0:
        raise Stop("unknown - git could not read the last commit on the copy folder", UNKNOWN)
    if last:
        when, _, message = last.partition("\n")
        if found.first < int(when) and note not in message.splitlines():
            raise Stop("refused - this set of lists is older than the last commit on the copy folder: list all six "
                       "collections again, then run again", REFUSED)
    return found, note


def lint_on_path():
    """Makes lint/ importable, from beside this script or else from ~/.claude."""
    sys.path.append(os.path.join(HERE, "..", "..", "lint"))
    sys.path.append(os.path.join(os.path.expanduser("~"), ".claude", "lint"))


def status_stale(top, ref, held):
    """True when `ref` holds step files and `held`, the status file's text or None for no file, was not built from them
    (`build.stepsTree`). A read that fails prints one line and is False."""
    try:
        lint_on_path()
        import ruled_store  # the one home of the step folder and its reads
        tree = ruled_store.step_tree_id(top, ref)
        if tree is None:
            raise OSError("git ls-tree failed")
        if not tree:
            return False
        try:
            built = json.loads(held)["build"]["stepsTree"]
        except (TypeError, ValueError, KeyError):
            built = None
        return built != tree
    except Exception as err:  # the status file never stops the write that carries it
        print("status.json not rebuilt: its age could not be read (%s)" % (str(err) or type(err).__name__))
        return False


def keep_unread(text, held):
    """`text`, a built status file, with what a build with no live file cannot read taken from `held`, the old file's text
    or None: the old `build.live` and `build.stalled`, with their read times, when the old file has pulls and the build has
    none, and each landed mark of a step the build marks nothing for (its checkout may be behind, or have no main)."""
    try:
        old = json.loads(held)["build"]
        data = json.loads(text)
        build, taken = data["build"], {}
        if "pulls" not in build.get("live", {}) and isinstance(old.get("live", {}).get("pulls"), list):
            taken.update((key, old[key]) for key in ("live", "stalled") if key in old)
        if old.get("landed"):
            taken["landed"] = {**old["landed"], **build.get("landed", {})}
    except (TypeError, ValueError, KeyError, AttributeError):  # no old file, or one with no such parts
        return text
    if all(build.get(key) == value for key, value in taken.items()):
        return text
    build.update(taken)
    return json.dumps(data, sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def copy_items(folder):
    """The item docs of the page copy `folder`, or None when they cannot be read. A copy with no items folder holds none."""
    path = os.path.join(folder, ITEMS)
    try:
        return list(docs_in(path, ITEMS).values()) if os.path.lexists(path) else []
    except (Stop, OSError):
        return None


def forward_waits(said):
    """Prints each line of the build's output `said` about a step that waits with no open item."""
    try:
        sys.path.insert(0, os.path.dirname(BUILD_SCRIPT))  # first: an installed package is named build
        import build
        for line in said.splitlines():
            if build.UNASKED_WAIT in line:
                print(line)
    except Exception as err:  # the line never stops the write that carries the status file
        print("unknown: the build's waiting steps were not read (%s)" % (str(err) or type(err).__name__))


def build_status(top, branch, ref, held, items):
    """The status file `roadmap build --status-json` writes from the record at `ref`, with what keep_unread takes from
    `held`, the old file's text or None; or None after one line that says why there is none. A whole file is a success
    whatever the build's exit code: it exits 1 on a stalled step. `items` is the waiting page's item docs, or None when
    they could not be read; the build's lines about waiting steps that no open one names are printed. Stopped only on a hang (decision hang-stop)."""
    try:
        import _nowindow  # page_check put hooks/ on the path
        script = BUILD_SCRIPT
        with tempfile.TemporaryDirectory() as scratch, tempfile.TemporaryFile() as errors:
            out = os.path.join(scratch, STATUS_FILE)
            extra = []
            if items is not None:
                extra = ["--wait-items", os.path.join(scratch, "items.json")]
                with open(extra[1], "w", encoding="utf-8") as handle:
                    json.dump(items, handle)
            code, said_out, hung = _nowindow.run_until_hang(
                [sys.executable, script, "--repo", top, "--record-branch", branch, "--record-ref", ref, "--status-json", out]
                + extra,
                cwd=top, env=dict(os.environ, GIT_TERMINAL_PROMPT="0"), stdin=subprocess.DEVNULL, stderr=errors)
            try:
                with open(out, encoding="utf-8") as handle:
                    text = handle.read()
                if isinstance(json.loads(text)["build"], dict):
                    forward_waits(said_out)
                    return keep_unread(text, held)
            except (OSError, ValueError, KeyError, TypeError):
                pass
            errors.seek(0)
            said = errors.read().decode("utf-8", errors="replace").strip().splitlines()
        why = "the build hung and was stopped" if hung else said[-1] if said else "the build exited %d" % code
    except Exception as err:
        why = str(err) or type(err).__name__
    print("status.json not rebuilt, the old file stays: %s" % why)
    return None


def status_verdict(verdict, unpushed):
    """`verdict`, but `unpushed` (commit_copies' second value) for a `same` copy: that commit is not pushed, and a `same`
    line reads as exported. status.json and a step file are no doc, so it is not `changed` either."""
    if verdict != "same" or not unpushed:
        return verdict
    return "%s, not pushed" % unpushed


def commit_refusal(top, placed, unchecked):
    """Why nothing may be committed for the copies at `placed` (place_in_checkout rows), or None."""
    if unchecked:
        return ("no picture was checked (%s). Once node runs, export again: that run commits the copy"
                % page_check.NODE_MISSING)
    if "." in [where for _top, where in placed]:
        return "a copy folder is the checkout root, so a commit would take every file. Export into the copy's own folder"
    try:
        branch = record_branch_of(top)
        code, head = git_out(top, "symbolic-ref", "--quiet", "HEAD")  # exit 1 is a detached HEAD
        if head == "refs/heads/" + branch or (code == 1 and holds_commit(top, "refs/remotes/origin/" + branch)):
            return None
    except Stop as stop:
        return str(stop)
    return "HEAD is neither on the record branch %s nor detached at its tip. Export in a worktree of that branch" % branch


def settle_steps(top):
    """Runs `roadmap build`'s settle on the checkout `top` and returns what it wrote (`build.settle`'s `wrote`). {} for a
    checkout with no roadmap data or no settle mark, and, after one line that says why, when the steps cannot be settled,
    with anything a partial run wrote put back. It never stops the export."""
    wrote = {}
    try:
        lint_on_path()
        import ruled_store  # the one home of the step folder and its reads
        if not ruled_store.has_data_dir(top):
            return {}
        sys.path.insert(0, os.path.dirname(BUILD_SCRIPT))  # first: an installed package is named build
        import build
        import git_reads  # page_check put hooks/ on the path
        if not os.path.isfile(os.path.join(top, build.SETTLED_MARK)):
            return {}
        base = git_reads.resolve_default_base(top) or "main"  # no ref names a default branch: settle's own default
        root = pathlib.Path(top)
        extra = build.extras(root, build.Tree(root))[0]
        found = build.settle(top, build.github_slug(root, extra), base.removeprefix("origin/"), wrote=wrote)
        if found["why"]:
            print("steps not settled: %s" % found["why"])
        elif found["noLine"]:
            print("steps left as they were, for want of a usable Step: line: %s"
                  % ", ".join("#%d" % number for number in found["noLine"]))
        return wrote
    except Exception as err:
        print("steps not settled: unknown (%s)" % (str(err) or type(err).__name__))
        unsettle(top, wrote)
        return {}


def unsettle(top, wrote):
    """Puts back each file settle wrote, and its index entry, so the next export settles again. A file that no longer
    holds what settle wrote has another writer's edit and stays."""
    if not wrote:
        return
    try:
        for rel, (prior, written, _clean) in wrote.items():
            path = pathlib.Path(top, rel)
            if written is None or path.read_bytes() == written:
                path.write_bytes(prior)
        # only an entry that was clean before settle: HEAD is what it held
        clean = [rel for rel, row in wrote.items() if row[2]]
        if clean:
            run = git_run(top, "reset", "-q", "--", *clean)
            if run.returncode != 0:
                raise OSError(run.stderr.strip())
    except (OSError, Stop) as err:
        print("the settled steps were not put back, check them by hand: %s" % err)


def tree_with(top, paths):
    """A commit no ref holds: HEAD with the working-tree `paths`, made through a scratch index, so the checkout's own
    index is untouched. The status build reads it before the one commit exists."""
    import _nowindow  # page_check put hooks/ on the path
    with tempfile.TemporaryDirectory() as scratch:
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(scratch, "index"))

        def step(*args):
            run = _nowindow.run(["git", "-C", top, *args], capture_output=True, text=True, env=env)
            if run.returncode != 0:
                raise Stop("unknown - git %s failed on the settled steps: commit them by hand. %s"
                           % (args[0], run.stderr.strip()), UNKNOWN)
            return run.stdout.strip()

        step("read-tree", "HEAD")
        step("add", "-A", "--", *paths)
        return step("commit-tree", step("write-tree"), "-p", "HEAD", "-m", "The settled steps, for the status build")


EXPORT_MESSAGE = "Export the page copy: %d file(s)"
EXPORT_DELETE_MESSAGE = "DELETE: %d file(s) from the page copy, %d changed in all"
# The subject of each commit an export makes, which `roadmap-write push-export` reads (hooks/roadmap_write.py).
EXPORT_SUBJECT = re.compile("|".join(re.escape(text).replace("%d", r"\d+") for text in (EXPORT_MESSAGE, EXPORT_DELETE_MESSAGE)))


def commit_copies(folders, unchecked=False, viewed=(), note=None):
    """One commit of what is uncommitted under the copy `folders` of one checkout, of the step files and the mark that
    settle_steps writes, and of no other path. It never pushes: the push stays the session's own act, which the
    roadmap-one-writer guard reads. Returns (ok, "<what> committed <short hash>" when the commit holds a status.json or a
    settled file, else None). A folder in no checkout is skipped. Clean folders with nothing settled are ok with no commit
    and no line, except a viewed folder whose `view.json` is missing or stale, which a run with node commits.
    Not ok, after a `not committed` line with the reason, when nothing may be committed (commit_refusal) or git refused:
    the copy is written either way. A refused run settles no step, and a clean copy is never refused for its HEAD. A
    folder in `viewed` (a waiting page copy) also gets its `view.json` (view.py) written, in the same commit; a view that
    is already what the file holds makes no diff. Its `status.json` is built again, into the same commit, when the step
    files of HEAD, or the settled ones, changed since the file's own build. An `unchecked` run (no node) builds no view,
    so a clean copy stays ok with no line. `note` is a last paragraph of the commit message."""
    folders = [folder for folder in folders if in_checkout(folder)]
    if not folders:
        return True, None
    top, wrote, committed = None, {}, False
    try:
        placed = [place_in_checkout(folder) for folder in folders]
        top, wheres, views, statuses = placed[0][0], [], {}, []  # statuses: (status path, folder, old text)
        # this read comes before each refusal, so a clean copy is never refused; a clean folder also stays out of the add
        for folder, (_top, where) in zip(folders, placed):
            if folder in viewed and not unchecked and os.path.isdir(folder):  # an unchecked run commits nothing, and node is what it lacks
                views[where] = view_change(folder)
                status, held = os.path.join(folder, STATUS_FILE), None
                if os.path.isfile(status):
                    with open(status, encoding="utf-8", errors="replace") as handle:
                        held = handle.read()
                statuses.append((status, where, held))
            if uncommitted(top, where) or views.get(where):
                wheres.append(where)
        stale = [row for row in statuses if status_stale(top, "HEAD", row[2])]
        # each refusal comes before settle and the add, so nothing is written or staged
        refusal = commit_refusal(top, placed, unchecked)
        if refusal:
            # a stale status file alone is refused too, but not for where HEAD stands
            if not wheres and (not stale or not (unchecked or "." in [where for _top, where in placed])):
                return True, None
            raise Stop(refusal, UNKNOWN)
        wrote = settle_steps(top)
        settled = [rel for rel, row in wrote.items() if row[2]]
        ref = "HEAD"
        if settled:
            ref = tree_with(top, settled)
            stale = [row for row in statuses if status_stale(top, ref, row[2])]
        if not wheres and not stale and not settled:
            return True, None
        for path, data in filter(None, views.values()):  # each refusal above came first: a refused run writes no view
            with open(path, "wb") as handle:
                handle.write(data)
        for status, where, held in stale:
            text = build_status(top, record_branch_of(top), ref, held, copy_items(os.path.dirname(status)))
            if text is not None:
                with open(status, "w", encoding="utf-8", newline="\n") as handle:
                    handle.write(text)
                if where not in wheres:
                    wheres.append(where)
        wheres += settled
        if not wheres:  # `git add -A` with no path would take every file
            return True, None
        run = git_run(top, "add", "-A", "--", *wheres)
        if run.returncode == 0:
            # --no-renames: a moved doc is a delete too, and the DELETE message lists every path that leaves
            run = git_run(top, "diff", "--cached", "--name-status", "--no-renames", "-z", "--", *wheres)
        if run.returncode == 0:
            fields = run.stdout.split("\0")
            staged = dict(zip(fields[1::2], fields[0::2]))  # {path: status letter}
            if not staged:  # the writes put back what HEAD already holds
                return True, None
            deleted = sorted(path for path, status in staged.items() if status == "D")
            message = ["-m", EXPORT_MESSAGE % len(staged)]
            if deleted:
                message = ["-m", EXPORT_DELETE_MESSAGE % (len(deleted), len(staged)),
                           "-m", "\n".join(deleted)]
            if note:
                message += ["-m", note]
            holds = [w for w in wheres if any(path == w or path.startswith(w + "/") for path in staged)]
            run = git_run(top, "commit", "-q", *message, "--", *holds)  # naming paths leaves other staged files staged
        if run.returncode == 0:
            committed = True
            made = git_out(top, "rev-parse", "--short", "HEAD")[1]
            print("committed %s" % made)
            if any("%s/%s" % (where, STATUS_FILE) in staged for where in views):
                return True, "%s committed %s" % (STATUS_FILE, made)
            return True, "steps committed %s" % made if any(path in staged for path in settled) else None
        why = "commit it by hand. %s" % (run.stderr + run.stdout).strip()
    except Stop as stop:
        why = str(stop)
    finally:
        if not committed:
            unsettle(top, wrote)
    print("not committed: the copy is written; %s" % why)
    return False, None


def rebuild(waiting, batches, collections=COLLECTIONS, page_rules=True):
    entries = read_copy(waiting, collections, page_rules)
    return "batches %d docs %d" % (write_batches(entries, batches), len(entries))


def live_docs(live, collections):
    """{collection: {doc_id: data}} of the live page's fetched folder. Each collection needs its folder and marker: a
    fetch cut short would make its missing docs look absent, and a merge would `set` over them."""
    if not os.path.isdir(live):
        raise Stop("unknown - the live folder %s is missing" % live, UNKNOWN)
    for name in sorted(os.listdir(live)):
        if name not in collections or not os.path.isdir(os.path.join(live, name)):
            raise Stop("unknown - %s/%s is not a collection folder" % (live, name), UNKNOWN)
    held = {}
    for name in collections:
        folder = os.path.join(live, name)
        if not os.path.isdir(folder):
            raise Stop("unknown - the live folder has no %s folder" % name, UNKNOWN)
        if not os.path.isfile(os.path.join(folder, MARKER)):
            raise Stop("unknown - live %s has no %s marker, so the fetch may have stopped early" % (name, MARKER), UNKNOWN)
        held[name] = docs_in(folder, name)
    return held


def number_of(data):
    """The `n` of an item, or None when it has none that is a whole number."""
    n = data.get("n") if isinstance(data, dict) else None
    return n if isinstance(n, int) and not isinstance(n, bool) else None


def renumber(fresh, entries, held):
    """The entries in `fresh` with each item whose `n` is taken given the next free `n` above the highest in the live
    page or the copy, in sorted doc_id order, and its answer given the same `n` and its item's id. (entries, count of
    items moved, {old n as a string: new n})."""
    taken = {number_of(data) for data in held["items"].values()} - {None}
    highest = max([n for n in (number_of(e["data"]) for e in entries if e["collection"] == "items") if n is not None]
                  + list(taken), default=0)
    moved, numbers = {}, {}
    for entry in sorted((e for e in fresh if e["collection"] == "items"), key=lambda e: e["doc_id"]):
        n = number_of(entry["data"])
        if n is None:
            continue
        if n in taken:
            highest += 1
            numbers.setdefault(str(n), highest)
            n = highest
            moved[entry["doc_id"]] = (n, entry["doc_id"])
        taken.add(n)
    result = []
    for entry in fresh:
        move = moved.get(entry["doc_id"])
        if move and entry["collection"] == "items":
            entry = dict(entry, data=dict(entry["data"], n=move[0]))
        elif move and entry["collection"] == "answers":
            entry = dict(entry, data=dict(entry["data"], n=move[0], item=move[1]))
        result.append(entry)
    return result, len(moved), numbers


def merged_design(copy, live_page):
    """(the live page's designData plus each copy key it lacks, count of keys added), or (None, 0) when the copy holds no
    page/designData.json. A copy with designs needs the live page's html, whose block must hold a JSON object."""
    path = os.path.join(copy, PAGE_FOLDER, DESIGN_FILE)
    if not os.path.isfile(path):
        return None, 0
    theirs = load_json(path, "%s/%s" % (PAGE_FOLDER, DESIGN_FILE))
    if not live_page:
        raise Stop("unknown - the copy holds %s/%s: pass --live-page, the live page's html" % (PAGE_FOLDER, DESIGN_FILE), UNKNOWN)
    ours = design_data(read_page(live_page)[1])
    if not (isinstance(ours, dict) and isinstance(theirs, dict)):
        raise Stop("unknown - the live page's designData and the copy's are not both JSON objects", UNKNOWN)
    added = {key: value for key, value in theirs.items() if key not in ours}
    return dict(ours, **added), len(added)


def merge(copy, live, batches, collections=COLLECTIONS, live_page=None, page_rules=True):
    """Batches of `set` entries for each doc of the repo copy that the live page lacks, the map of renumbered `n` and the
    merged designData. The live page wins. A copy answer is kept when the live page holds its item."""
    entries = read_copy(copy, collections, page_rules)
    held = live_docs(live, collections)
    live_items = held.get("items", {})
    fresh = [e for e in entries if e["doc_id"] not in held[e["collection"]]
             and not (e["collection"] == "answers" and e["doc_id"] in live_items)]
    kept = len(entries) - len(fresh)
    if not fresh:
        raise Stop("unknown - the live page already holds all %d doc(s) of the copy; nothing to write" % len(entries), UNKNOWN)
    moved, numbers = 0, {}
    if "items" in collections:
        fresh, moved, numbers = renumber(fresh, entries, held)
    design, added = merged_design(copy, live_page)
    count = write_batches(fresh, batches)
    with open(os.path.join(batches, "renumbered.json"), "w", encoding="utf-8", newline="") as handle:
        handle.write(canonical(numbers))
    if design is not None:
        with open(os.path.join(batches, DESIGN_FILE), "w", encoding="utf-8", newline="") as handle:
            handle.write(script_safe(canonical(design)))
    return "batches %d docs %d kept-live %d renumbered %d designs %d" % (count, len(fresh), kept, moved, added)


def main(argv):
    ap = argparse.ArgumentParser(description="Copy the waiting page's database into the repo, or build batches back from it.")
    ap.add_argument("--fetched", help="the folder `ArtifactData list` saved, one folder per collection")
    ap.add_argument("--from-session", action="store_true",
                    help="with --out: export the newest db_list chain of each collection in this session's transcript")
    ap.add_argument("--out", help="the waiting-data folder to copy into")
    ap.add_argument("--page", help="the fetched page.html, copied with its designData block; --from-session needs it")
    ap.add_argument("--allow-empty", action="append", default=[], metavar="COLLECTION",
                    help="a collection that really emptied: lifts the unknown stop; deletes no waiting doc")
    ap.add_argument("--all", help="the repo root whose artifacts registry lists each artifact to export")
    ap.add_argument("--worktree", help="with --all: the record branch worktree each artifact's export path is under")
    ap.add_argument("--no-commit", action="store_true", help="with --all or an export: write the copy and make no commit")
    ap.add_argument("--check", action="store_true", help="with --fetched: --page runs the picture checks, --batches names the batch cards "
                                                        "the fetch lacks; writes nothing")
    ap.add_argument("--account", help="with --all: export only the entries of this account label; with --all or an export: "
                                      "record this account's open sightings, which a delete needs")
    ap.add_argument("--rebuild", help="the waiting-data folder to read batches from")
    ap.add_argument("--batches", help="the folder to write batch-NNN.json into")
    ap.add_argument("--merge", help="the repo copy whose docs the live page lacks are batched")
    ap.add_argument("--live", help="with --merge: the folder `ArtifactData list` saved from the live page, markers included")
    ap.add_argument("--live-page", help="with --merge: the live page's fetched html, for its designData block")
    ap.add_argument("--collections", nargs="+", metavar="NAME",
                    help="with --rebuild or --merge: the collection folders to allow, in place of the waiting page's six")
    args = ap.parse_args(argv)
    if args.collections is not None and not (args.rebuild or args.merge):
        ap.error("--collections goes with --rebuild or --merge")
    for name in args.collections or ():
        if not COLLECTION_SLUG.fullmatch(name):
            ap.error("--collections names are slugs: letters, digits, _ and -, starting with a letter or digit: %r" % name)
        if name == PAGE_FOLDER:
            ap.error("--collections cannot name %r: that folder holds the page and its files" % PAGE_FOLDER)
    all_mode = bool(args.all or args.worktree)
    merge_mode = bool(args.merge or args.live)
    export_mode = bool(args.from_session or args.out or args.page or (args.fetched and not all_mode and not merge_mode))
    rebuild_mode = bool(args.rebuild or (args.batches and not merge_mode and not args.check))
    if args.live_page and not args.merge:
        ap.error("--live-page goes with --merge")
    if merge_mode and not (args.merge and args.live and args.batches):
        ap.error("--merge needs --live DIR and --batches DIR: --merge DIR --live DIR --batches DIR")
    if [all_mode, export_mode, rebuild_mode, merge_mode].count(True) != 1 or (all_mode and not (args.all and args.fetched and args.worktree)) \
            or (export_mode and not ((args.fetched or args.from_session) and args.out) and not args.check) or (rebuild_mode and not (args.rebuild and args.batches)):
        ap.error("use --from-session --out DIR --page FILE, or --fetched DIR --out DIR [--page FILE], or --all ROOT --fetched DIR --worktree DIR, or --rebuild DIR --batches DIR, or --merge DIR --live DIR --batches DIR")
    if args.from_session and (args.fetched or args.check or not export_mode):
        ap.error("--from-session goes with --out DIR, never with --fetched or another mode")
    if args.account is not None and (args.check or not (all_mode or export_mode)):
        ap.error("--account goes with --all")
    if args.no_commit and (args.check or not (all_mode or export_mode)):
        ap.error("--no-commit goes with --all or an export")
    if args.check:  # after the --account usage error, so a misused --account fails as it does without --check
        if all_mode or rebuild_mode or merge_mode or args.out or not args.fetched or bool(args.page) == bool(args.batches):
            ap.error("--check takes --fetched DIR and one of --page FILE or --batches DIR, and nothing else")
        try:
            return check_batch(args.fetched, args.batches) if args.batches else check_only(args.fetched, args.page)
        except Stop as stop:
            print(str(stop))
            return stop.code
        except Exception as err:
            print("unknown - the run crashed (%s)" % type(err).__name__)
            return CRASH
    if export_mode and any(name not in COLLECTIONS for name in args.allow_empty):
        ap.error("--allow-empty names one of: %s" % ", ".join(COLLECTIONS))
    try:
        if all_mode:
            return export_all(os.path.abspath(args.all), args.fetched, args.worktree, args.allow_empty, args.account,
                              not args.no_commit)
        unknown, held, committed, proof = None, [], True, None
        if export_mode:
            if not args.from_session and session_transcript():
                raise Stop("refused - this session's transcript can be read, so no folder made by hand is exported: list "
                           "the six collections with db_list, then run with --from-session in place of --fetched", REFUSED)
            if args.from_session and not args.page:  # without it the docs are copied and the page's own code in git goes stale
                raise Stop("refused - no page file: --from-session needs --page FILE, a fresh read of the live page, or "
                           "the copy keeps old page code", REFUSED)
            if args.from_session or in_checkout(args.out):
                check_record_branch(args.out, first=True)  # before any write
                refuse_switched(args.out)
            docs, note = None, None
            if args.from_session:
                found, note = session_set(args.out, args.page)
                docs = found.docs
                if args.account is not None and any(found.accounts) and args.account not in found.accounts:
                    raise Stop("refused - --account %s is not the label of the listed page's link (%s)"
                               % (args.account, ", ".join(found.accounts)), REFUSED)
                if args.account is None and any(found.accounts):
                    proof = ("account: the listed page's link is labelled %s; pass --account to record sightings and "
                             "delete closed items" % ", ".join(found.accounts))
            else:
                proof = ("copy unproven: no transcript of this session can be read, so nothing shows the folder holds "
                         "the page's own lists")
            verdict, unknown, held = export(args.fetched, args.out, args.page, args.allow_empty, account=args.account,
                                            docs=docs)
            if not args.no_commit:
                verdict = leftover_verdict(verdict, args.out)
                committed, unpushed = commit_copies([args.out], node_missing(unknown), [args.out], note)
                verdict = status_verdict(verdict, unpushed)
        elif merge_mode:
            if os.path.isdir(args.merge):
                check_record_branch(args.merge)
            verdict = merge(args.merge, args.live, args.batches, tuple(args.collections or COLLECTIONS), args.live_page,
                            args.collections is None)
        else:
            if os.path.isdir(args.rebuild):
                check_record_branch(args.rebuild)
            verdict = rebuild(args.rebuild, args.batches, tuple(args.collections or COLLECTIONS), args.collections is None)
    except Stop as stop:
        print(str(stop))
        return stop.code
    except Exception as err:  # a crash is unknown, never a silent pass or a traceback the reader scrolls past
        print("unknown - the run crashed (%s)" % type(err).__name__)
        return CRASH
    if unknown:  # before the verdict, so the verdict stays the last line (hooks/feedback_guard.py reads `same` on any line)
        print(unknown)
    if proof:
        print(proof)
    print(verdict)
    for line in held:
        print(line)
    if node_missing(unknown):
        return UNKNOWN
    if not committed:
        return CRASH
    return HELD if held else 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "hooks"))
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv[1:]))
