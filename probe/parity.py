"""Verdict parity of probe/ask_record.py against the old entry points.

    python3 probe/parity.py fixtures   run hooks/test_question_form.py with the three old entry points shadowed
    python3 probe/parity.py items      every item version under waiting/items on origin/roadmap
"""
import collections
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "hooks"))
import ask_record  # noqa: E402
import question_form as q  # noqa: E402

COUNT = collections.Counter()
DIFFS = collections.defaultdict(list)  # (surface, mode, class) -> [(old, new)]
SEEN = set()


def compare(surface, old, news, key):
    """`news` is {mode: verdict thunk}."""
    COUNT[surface, "calls"] += 1
    fresh = (surface, key) not in SEEN
    SEEN.add((surface, key))
    if fresh:
        COUNT[surface, "distinct"] += 1
        COUNT[surface, "old:" + (old[0] or "pass")] += 1
    for mode, thunk in news.items():
        try:
            new = thunk()
        except Exception as exc:
            new = ("RAISED", "%s: %s" % (type(exc).__name__, exc))
        if tuple(new) != tuple(old) and (old, new) not in DIFFS[surface, mode, "rule" if old[0] != new[0] else "text"] + DIFFS[surface, mode, "pass/refuse"]:
            if bool(old[0]) != bool(new[0]):
                kind = "pass/refuse"
            else:
                kind = "rule" if old[0] != new[0] else "text"
            DIFFS[surface, mode, kind].append((old, new))


def key_of(*parts):
    return json.dumps(parts, sort_keys=True, default=repr)


MODES = ("canonical", "as-main")
ALL_FORM = ("lines", "effects", "source", "departs", "recommend", "waiting", "sentence", "pointer")


def shadow():
    chat, item, reply = q.chat_hit, q.item_hit, q.reply_form_hit

    def chat_wrap(tool_input):
        old = chat(tool_input)
        compare("box", old, {m: (lambda m=m: ask_record.box_hit(tool_input, m)) for m in MODES}, key_of(tool_input))
        return old

    def item_wrap(op, entry, cwd="", session_id=None):
        old = item(op, entry, cwd, session_id)
        compare("page", old, {m: (lambda m=m: ask_record.page_hit(op, entry, cwd, session_id, m)) for m in MODES},
                key_of(op, q._write_data(entry, cwd) if op != "str_replace" else entry, cwd, session_id, old))
        return old

    def reply_wrap(section):
        old = reply(section)
        compare("reply", old, {m: (lambda m=m: ask_record.reply_hit(section, m)) for m in MODES}, key_of(section))
        # What the reply would newly be refused for if it took every form check.
        if not old[0] and ("reply-strict", section) not in SEEN:
            SEEN.add(("reply-strict", section))
            for ask in ask_record.from_reply(section):
                for name in ("departs", "waiting"):
                    if ask_record.CHECKS[name](ask)[0] or (name == "waiting" and not q.waiting_filled(ask.text)):
                        COUNT["reply", "passes-today-but-no-" + name] += 1
                if not q.GAIN_TEXT.search(section) or not q.LOSE_TEXT.search(section):
                    COUNT["reply", "passes-today-but-no-gain-or-lose"] += 1
                if "Source:" not in section:
                    COUNT["reply", "passes-today-but-no-source"] += 1
        return old

    q.chat_hit, q.item_hit, q.reply_form_hit = chat_wrap, item_wrap, reply_wrap


def report():
    print("COUNTS")
    for key in sorted(COUNT):
        print("  %s %s %d" % (key[0], key[1], COUNT[key]))
    print("DIFFS (distinct inputs)")
    if not DIFFS:
        print("  none")
    for key in sorted(k for k in DIFFS if DIFFS[k]):
        print("  %s %s %s: %d" % (key + (len(DIFFS[key]),)))
        shapes = collections.Counter((o[0], o[1][:70], n[0], n[1][:70]) for o, n in DIFFS[key])
        for shape, n in shapes.most_common(6):
            print("     %dx old=(%s) %r new=(%s) %r" % (n, shape[0], shape[1], shape[2], shape[3]))


def run_fixtures():
    shadow()
    import io
    import contextlib
    sys.argv = ["test_question_form.py"]
    import test_question_form
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = test_question_form.main()
    lines = out.getvalue().strip().splitlines()
    print("suite exit %d: %s" % (code, lines[-1] if lines else ""))
    for line in [line for line in lines if line.startswith("FAIL")][:8]:
        print("  " + line[:200])
    report()


def git(*args, **kw):
    return subprocess.run(("git", "-C", REPO) + args, capture_output=True, check=True, **kw).stdout


def versions():
    """[(commit, path, old blob or None, new blob)] oldest first."""
    log = git("log", "--reverse", "--raw", "--no-renames", "--no-abbrev", "--format=", "origin/roadmap", "--",
              "waiting/items").decode()
    found = []
    for line in log.splitlines():
        meta, path = line.split("\t", 1)
        _, _, old, new, _ = meta.split()
        if set(new) != {"0"}:
            found.append((path, None if set(old) == {"0"} else old, new))
    return found


def blobs(ids):
    raw = git("cat-file", "--batch", input=("\n".join(ids) + "\n").encode())
    out, at = {}, 0
    while at < len(raw):
        end = raw.index(b"\n", at)
        head = raw[at:end].split()
        size = int(head[2])
        try:
            out[head[0].decode()] = json.loads(raw[end + 1:end + 1 + size])
        except ValueError:
            out[head[0].decode()] = None
        at = end + 2 + size
    return out


def run_items(limit=None):
    global MODES
    MODES = ("canonical",)  # the page's order on main is the canonical one, so a second mode repeats it
    import functools
    q._page_repo = functools.lru_cache(maxsize=None)(q._page_repo)
    q._read_steps = functools.lru_cache(maxsize=None)(q._read_steps)  # the roadmap steps: read once, not per item
    shadow()
    found = versions()[:limit]
    docs = blobs(sorted({b for _, old, new in found for b in (old, new) if b}))
    print("item versions %d, distinct blobs %d" % (len(found), len(docs)))
    done = set()
    for path, old, new in found:
        data, before = docs.get(new), docs.get(old) if old else None
        doc_id = os.path.basename(path)[:-5]
        if not isinstance(data, dict):
            COUNT["page", "unreadable-version"] += 1
            continue
        if new not in done:
            done.add(new)
            q.item_hit("set", {"doc_id": doc_id, "data": data}, REPO)
            COUNT["page", "input:set-as-stored"] += 1
            # The same version as if written today, so no rule's `added` cutoff hides a check.
            q.item_hit("set", {"doc_id": doc_id, "data": dict(data, added="2026-12-31T00:30:00-06:00")}, REPO)
            COUNT["page", "input:set-as-new"] += 1
        if not isinstance(before, dict):
            continue
        changed = {k: v for k, v in data.items() if before.get(k) != v}
        if changed:
            q.item_hit("update", {"doc_id": doc_id, "data": changed}, REPO)
            COUNT["page", "input:update"] += 1
        for field in ("context", "title", "why", "command", "holds"):
            a, b = before.get(field), data.get(field)
            if isinstance(a, str) and isinstance(b, str) and a != b:
                q.item_hit("str_replace", {"doc_id": doc_id, "field": field, "old_str": a, "new_str": b}, REPO)
                COUNT["page", "input:str_replace"] += 1
    report()


if __name__ == "__main__":
    if sys.argv[1] == "fixtures":
        run_fixtures()
    else:
        run_items(int(sys.argv[2]) if len(sys.argv) > 2 else None)
