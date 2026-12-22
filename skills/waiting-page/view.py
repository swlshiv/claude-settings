#!/usr/bin/env python3
"""The view of the waiting copy: `waiting/view.json`, the file the phone page reads in place of the whole store (skill
waiting-page, decision page-moves-off-claude-artifacts, slice 2).

    build_view(store_dir) -> bytes      view_of(docs) -> bytes, the same from docs already read (store_write.py)

`store_dir` is the waiting copy: one folder per collection, each doc a `<doc id>.json`. The view holds
  items      every item that is not closed, every arbiter ruling, and every closed line not yet read;
  answers, receipts   only those whose doc id is a kept item's;
  asks, groups        whole;
  meta       {"page": the meta/page doc, "lastSend": the stored `at` text of the latest Send over the whole store}.
A Send is an answer's `at` or an item's `lastAnswer.at`, closed and dropped items included.
"Ruling" and "read" are the page's own definitions: this file runs the page's `isRuling` and `isRead` lines from page.html
in node, so the view and the page cannot disagree. "Closed line" (a closed item, no ruling, with a readable `closed` time)
is defined here: the page draws no closed item. The text is export_page.canonical: sorted
keys, two-space indent, a final newline, no build time.

Cost: one node start per build; build_view also reads each doc file once. No git, no network, no timer.
"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import export_page  # noqa: E402  the one home of canonical and docs_in
import page_check  # noqa: E402  the one home that runs node; it puts hooks/ on the path for _nowindow

PAGE_FILE = os.path.join(HERE, "page.html")
VERSION = 1
PAGE_NAMES = ("isRuling", "readAt", "isRead")  # the page's one-line consts the filter needs

# Runs in node: argv[1] is page.html, stdin is {"items": {...}, "answers": {...}}. It evaluates the page's own const lines
# named in `names`, then prints {"keep": [kept item doc ids], "lastSend": the latest Send's stored text or null}.
NODE_SCRIPT = r"""
const fs = require("fs"), vm = require("vm");
const names = JSON.parse(process.argv[2]);
const html = fs.readFileSync(process.argv[1], "utf8");
const lines = names.map((name) => {
  const found = html.match(new RegExp("^const " + name + " = .*$", "gm"));
  if (!found || found.length !== 1) { process.stderr.write("the page has no one line `const " + name + " = ...`\n"); process.exit(3); }
  return found[0];
});
const page = vm.createContext({});
vm.runInContext(lines.join("\n") + "\nthis.isRuling = isRuling; this.isRead = isRead;", page);
const store = JSON.parse(fs.readFileSync(0, "utf8"));
const isClosedLine = (it) => it.status === "closed" && !page.isRuling(it) && !isNaN(Date.parse(typeof it.closed === "string" ? it.closed : ""));
const kept = (it) => !(it && it.status === "closed") || page.isRuling(it) || (isClosedLine(it) && !page.isRead(it));
let best = null, bestTime = -Infinity;
const send = (text) => {
  const time = typeof text === "string" ? Date.parse(text) : NaN;
  if (!isNaN(time) && (time > bestTime || (time === bestTime && text > best))) { best = text; bestTime = time; }
};
for (const a of Object.values(store.answers)) send(a && a.at);
for (const it of Object.values(store.items)) send(it && it.lastAnswer && it.lastAnswer.at);
process.stdout.write(JSON.stringify({ keep: Object.keys(store.items).filter((id) => kept(store.items[id])), lastSend: best }));
"""


class ViewError(Exception):
    """The view could not be built; the text says why. Never a partial view."""


def read_collections(store_dir):
    """{collection: {doc id: data}} for each waiting collection folder; a missing folder is empty."""
    docs = {}
    for name in export_page.COLLECTIONS:
        folder = os.path.join(store_dir, name)
        try:
            docs[name] = export_page.docs_in(folder, name) if os.path.isdir(folder) else {}
        except export_page.Stop as stop:  # export_page may be a second copy of __main__: its Stop is not the caller's
            raise ViewError(str(stop))
    return docs


def run_filter(docs):
    """(kept item doc ids, the latest Send's stored text or None) from the page's own definitions, run in node."""
    import _nowindow  # the one home of a no-window child start (hooks/_nowindow.py)
    node = shutil.which("node")
    if node is None:
        raise ViewError(page_check.NODE_MISSING)
    try:
        with tempfile.TemporaryFile() as payload, tempfile.TemporaryFile() as errors:
            payload.write(json.dumps({"items": docs["items"], "answers": docs["answers"]}).encode("utf-8"))
            payload.seek(0)
            code, out, hung = _nowindow.run_until_hang([node, "-e", NODE_SCRIPT, PAGE_FILE, json.dumps(PAGE_NAMES)],
                                                       stdin=payload, stderr=errors)
            errors.seek(0)
            said = errors.read().decode("utf-8", errors="replace").strip().splitlines()
    except OSError as err:
        raise ViewError(str(err.strerror or err))
    if hung:
        raise ViewError("node hung and was stopped")
    if code != 0:
        raise ViewError("the view filter failed: %s" % (said or ["exit %d" % code])[-1])
    found = json.loads(out)
    return found["keep"], found["lastSend"]


def build_view(store_dir):
    """The bytes of `waiting/view.json` for the copy `store_dir`. Raises ViewError when it cannot be built."""
    return view_of(read_collections(store_dir))


def view_of(docs):
    """build_view from `docs`, {collection: {doc id: data}} with every collection of export_page.COLLECTIONS."""
    keep, last_send = run_filter(docs)
    kept = set(keep)
    view = dict(  # every collection, whole unless narrowed here
        docs,
        v=VERSION,
        items={doc_id: docs["items"][doc_id] for doc_id in keep},
        answers={doc_id: data for doc_id, data in docs["answers"].items() if doc_id in kept},
        receipts={doc_id: data for doc_id, data in docs["receipts"].items() if doc_id in kept},
        meta={"page": docs["meta"].get("page"), "lastSend": last_send},
    )
    return export_page.canonical(view).encode("utf-8")
