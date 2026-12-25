#!/usr/bin/env python3
"""The view of the waiting copy: `waiting/view.json`, the file the phone page reads in place of the whole store (skill
waiting-page, decision page-moves-off-claude-artifacts, slice 2).

    build_view(store_dir) -> bytes      view_of(docs) -> bytes, the same from docs already read (store_write.py)

`store_dir` is the waiting copy: one folder per collection, each doc a `<doc id>.json`. The view holds
  items      every item the page holds open, and every arbiter ruling. A closed item, or one that a close answer which
             is not stale closed, is dropped unless it is a ruling;
  answers, receipts   only those whose doc id is a kept item's, or the `park.<id>` of a meta/page.parked line the page
             lists;
  asks, groups        whole;
  meta       {"page": the meta/page doc, "lastSend": the stored `at` text of the latest Send over the whole store}.
A Send is an answer's `at` or an item's `lastAnswer.at`, closed and dropped items included.
"Open", "ruling" and "parked line" are the page's own definitions: this file runs those lines of page.html in node, so
the view and the page cannot disagree. The text is export_page.canonical: sorted keys, two-space indent, a final
newline, no build time.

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
# The page's one-line consts the filter runs, each as the start of its line: the page has a second `byId` of another shape.
PAGE_STARTS = ("const ts = (", "const isRuling = (", "const byId = (", "const staleAnswer = (", "const closedByAnswer = (",
               "const openOf = (", "const settleItems = (", "const ACTS = [", "const parkList = (")

# Runs in node: argv[1] is page.html, stdin is {"items": {...}, "answers": {...}, "page": meta/page or null}. It evaluates
# the page's lines that start as argv[2] names, over a `state` and a `feed` filled as the page fills them, then prints
# {"keep": [kept item doc ids], "parks": [`park.<id>` doc ids], "lastSend": the latest Send's stored text or null}.
NODE_SCRIPT = r"""
const fs = require("fs"), vm = require("vm");
const starts = JSON.parse(process.argv[2]);
const html = fs.readFileSync(process.argv[1], "utf8").split("\n");
const lines = starts.map((start) => {
  const found = html.filter((line) => line.startsWith(start));
  if (found.length !== 1) { process.stderr.write("the page has no one line that starts `" + start + "`\n"); process.exit(3); }
  return found[0];
});
const store = JSON.parse(fs.readFileSync(0, "utf8"));
const all = Object.entries(store.items).filter(([, it]) => it).map(([id, it]) => ({ ...it, id }));
const page = vm.createContext({ state: { items: [], answers: store.answers, meta: store.page }, feed: { all } });
const found = vm.runInContext(lines.join("\n") + `
settleItems();
({ keep: [...state.items, ...feed.all.filter(isRuling)].map((i) => i.id),
   parks: parkList().filter((p) => typeof p.id === "string").map((p) => parkKey(p.id)) });`, page);
let best = null, bestTime = -Infinity;
const send = (text) => {
  const time = typeof text === "string" ? Date.parse(text) : NaN;
  if (!isNaN(time) && (time > bestTime || (time === bestTime && text > best))) { best = text; bestTime = time; }
};
for (const a of Object.values(store.answers)) send(a && a.at);
for (const it of Object.values(store.items)) send(it && it.lastAnswer && it.lastAnswer.at);
process.stdout.write(JSON.stringify({ keep: found.keep, parks: found.parks, lastSend: best }));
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
    """(kept item doc ids, parked record doc ids, the latest Send's stored text or None) from the page's own
    definitions, run in node."""
    import _nowindow  # the one home of a no-window child start (hooks/_nowindow.py)
    node = shutil.which("node")
    if node is None:
        raise ViewError(page_check.NODE_MISSING)
    try:
        with tempfile.TemporaryFile() as payload, tempfile.TemporaryFile() as errors:
            payload.write(json.dumps({"items": docs["items"], "answers": docs["answers"],
                                      "page": docs["meta"].get("page")}).encode("utf-8"))
            payload.seek(0)
            code, out, hung = _nowindow.run_until_hang([node, "-e", NODE_SCRIPT, PAGE_FILE, json.dumps(PAGE_STARTS)],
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
    return found["keep"], found["parks"], found["lastSend"]


def build_view(store_dir):
    """The bytes of `waiting/view.json` for the copy `store_dir`. Raises ViewError when it cannot be built."""
    return view_of(read_collections(store_dir))


def view_of(docs):
    """build_view from `docs`, {collection: {doc id: data}} with every collection of export_page.COLLECTIONS."""
    keep, parks, last_send = run_filter(docs)
    records = set(keep) | set(parks)  # the doc ids an answer or a receipt may have in the view
    view = dict(  # every collection, whole unless narrowed here
        docs,
        v=VERSION,
        items={doc_id: docs["items"][doc_id] for doc_id in keep},
        answers={doc_id: data for doc_id, data in docs["answers"].items() if doc_id in records},
        receipts={doc_id: data for doc_id, data in docs["receipts"].items() if doc_id in records},
        meta={"page": docs["meta"].get("page"), "lastSend": last_send},
    )
    return export_page.canonical(view).encode("utf-8")
