#!/usr/bin/env python3
"""Say whether a page answer a session fetched is the owner's grant (skill waiting-page, "Read the answers" and "Route and close").

A receiving session reads the owner's answer itself and never trusts a peer's relay text. A script cannot call
ArtifactData, so the session makes a fetch folder, fetches into it, then runs this checker:

    python3 ~/.claude/skills/waiting-page/page_grant.py --new-fetch PARENT   (prints `fetch DIR`)
    ArtifactData get collection=answers doc_id=ID out_dir=DIR   (an absent doc saves no file)
    ArtifactData get collection=items   doc_id=ID out_dir=DIR
    python3 ~/.claude/skills/waiting-page/page_grant.py --root REPO_ROOT --page-url URL --item ID --fetched DIR [--pick KEY] [--as-lane SLUG]

DIR holds `answers/ID.json` and `items/ID.json`, the data object of each doc. `--new-fetch` makes DIR empty and writes
the stamp `DIR.stamp` beside it, outside DIR. A check uses the stamp up (renames it `DIR.stamp.used`), so each fetch
folder is checked once. REPO_ROOT is the repo of the page; its
extras file holds the artifacts registry (lint/layout.py `artifacts()`). --pick is the pick the peer relayed: a key,
or `a+c` for a multi item; the page's choice must equal it exactly. A decision is never counted without it.
--as-lane is the receiver's own lane slug, or its tier when its lane is a tier (the `lane` value the owning session wrote).
Only a routed close (rule 4) needs it.

Verdict, one line on stdout, then exit:
  counted item=ID n=N choice=C at=T label=L [note=JSON]  exit 0. Choice of a multi item: keys joined by `+`.
                                                 L is the picked option's label as one JSON string, a JSON list of
                                                 labels for a multi item, or null for an overturn. It names the act.
  not counted: REASON                            exit 1. REASON names the failed rule.
  held: REASON                                   exit 3. The answer names an option the item no longer holds at that key;
                                                 the owner confirms in words. It is never a grant.
  unknown: REASON                                exit 2. No readable registry, no waiting-page entry (a `--mail` check
                                                 of a hosted repo needs none), a fetched file that is not one JSON
                                                 object, or a crash.
Counted only when all hold:
  1. Rule 2's stamp is used up first. Then --page-url names the repo's page (layout.is_waiting_page_url): the registry's
     claude.ai artifact or its hosted address.
  2. DIR came from this fetch: `--new-fetch` made it (its stamp names DIR), no check used it before, it holds nothing
     but answers/ID.json and items/ID.json, and no file in it is older than the stamp. A folder made by hand, a reused
     folder (an answer the owner withdrew stays in it, as a re-fetch of an absent doc saves no file), or a file copied
     with its old time (`cp -p`) is not counted. A plain copy gets a new time, so the checker cannot see it.
     A check uses the folder up first, so every verdict uses it up: a retry fetches again into a new folder.
     answers/ID.json and items/ID.json exist. Relay text alone never counts.
  3. The answer's `item` is --item (the item is read by its key, which is its id), and the answer's `n` is the item's `n`.
  4. The item is open: `status` is `open`, or absent (the page hides only `closed`, page.html `state.items`). A closed
     item takes no answer, except an arbiter ruling (`arbiter` true, written closed) answered `overturn`, and a routed
     close: `status` is `closed`, `lane` and `home` are strings non-empty after strip, `arbiter` is not true, and
     `lastAnswer.at` equals the answer's `at`, and --as-lane, after strip, equals the item's `lane`: the receiver passes its
     own lane, so the owning session on another lane, or a call with no --as-lane, is not counted. An open item and a closed
     arbiter overturn need no --as-lane. Routing closes the item at once and keeps `lastAnswer` and answers/ID.
  5. The answer's `at` is later than the item's `added`: an earlier answer belongs to an earlier ask. Both carry a
     time zone (`Z` or an offset); one without is not counted.
  6. A decision (`kind` absent or `decision`): `choice` is the key of one option, or `overturn` when the item's `arbiter`
     is true. `none` never counts: it asks for new options, and the routing session judges a direction. A `multi` item
     takes a non-empty list of distinct keys; a list on a pick-one item or a string on a multi item does not count.
  7. --pick is given and the choice equals it.
Held, not counted (ruling R60, decision option-keys-are-letters): an answer that names an option the item no longer holds
at that key. The line is `held: REASON`, exit 3, and the REASON says the owner confirms in words. It is judged after
rule 7, so a pick that differs from the choice stays `not counted`. It applies when:
  8. The answer carries `optionId` and it is not the id of the item's option at the choice key. With no `optionId`, a
     `label` ("A: Red") whose letter is not that option's position letter, or whose text is not that option's label.
     An answer with neither field is judged by its choice alone, as before.
  9. The choice is a key the item does not hold, and equals --pick (a letter that moved, or an option that was removed).
A task (`kind: task`) is never counted, with or without `done`: a task answer grants no act.

In a repo that has switched to the hosted page (`layout.hosted_page(root)` is an address), the old claude.ai page can
still show an answer that changed since. `--fetched` then fetches the record branch once, and:
  - rules 3 to 9 read git's item, not the fetched one.
  - git holds an answer that differs in item, n, at, choice or note: `not counted`, a different or newer answer sits
    on the new page. When the fetched `at` is the later one: the old page holds the later answer, ask him in words.
  - git holds the same answer with a follow-up or a message the fetched one lacks: judged as above, and a counted line
    is followed by WROTE_MORE on a second line.
  - git holds none but its history held this one: `not counted`, git removed it, taken back or filed. Git never held
    it: judged as above.
  - the branch cannot be fetched or read, or its history is cut off by a shallow clone: `unknown`.

`--mail` judges an answer that came as page mail (decision page-moves-off-claude-artifacts, "page_grant mail mode"):

    python3 ~/.claude/skills/waiting-page/page_grant.py --root CHECKOUT --item ID --pick KEY [--as-lane SLUG] --mail [--page-url URL]

The store is the record branch of CHECKOUT's origin, the mail is MAILBOX_REPO's, at `repo/<owner>-<repo>`. A repo with a
hosted page (`layout.hosted_page(root)` is an address, read from the record branch as last fetched) needs no waiting-page
registry entry; any other repo needs one, as for `--fetched`. The mailbox is
fetched first, then the record branch. Rule 1's URL test applies to a --page-url that is given; the checkout names the
page without one. Rules 3 to 9 apply, and all of these too:
  0. The page mark (waiting/meta/page.json on the record branch) holds `hosted`, true or false: the repo switched to the
     hosted page. False is the way back, and mail he sent before it still counts.
  a. The store commit that last wrote waiting/answers/ID.json names the mail in its `Mail:` line. An undo mail there is
     `held:`: the owner confirms in words.
  b. done/<addr>/<mail id>.md exists at the tip of the mail branch. An answer the page took back has no such file.
  c. No open mail at the address names the item.
  d. The mail is of kind answer, its `from` starts with `page/`, and its body is the stored answer.
  e. The author of the commit that added the mail is PAGE_BOT, the App's bot name. While PAGE_BOT is unset, the best
     verdict is `unknown`.
A mailbox or record branch that cannot be read is `unknown`.

Cost: one python process per call. `--new-fetch` makes one folder and writes one stamp file. A `--fetched` check reads the
extras file, the stamp and two fetched files, and renames the stamp once. It starts at most one git process (the page
mark read, lint/layout.py) and uses no network. In a switched repo it starts at most eight, one of them a fetch of the
record branch into its tracking ref, however long the history. A `--mail` check starts
about a dozen git processes, however many mails are open, fetches into the mail cache and the record branch's tracking
ref, and writes nothing else. No timer, no log, no model call.
"""
import argparse
import json
import os
import re
import sys
import tempfile
from datetime import datetime

HERE = os.path.dirname(os.path.realpath(__file__))

COUNTED, NOT_COUNTED, UNKNOWN, HELD = 0, 1, 2, 3

# The check's flags, its two commands and the counted line. settings.json's "Relayed Grant" auto-mode entry quotes
# COMMAND, MAIL_COMMAND and COUNTED_LINE; hooks/test_auto_mode_allow.py pins the entry to them. The parser and the printed
# line are built from these, so a renamed flag or a reworded line breaks that pin.
CHECK_FLAGS = (("--root", "<repo>", "repo root of the page (holds the extras file)"),
               ("--page-url", "<url>", "the page URL the session was given"),
               ("--item", "<id>", "the item id"),
               ("--fetched", "<dir>", "the --new-fetch folder with answers/<id>.json and items/<id>.json"),
               ("--pick", "<key>", "the pick a peer relayed: a key, or a+c for several"),
               ("--as-lane", "<slug>", "the receiver's own lane slug (or tier): a routed close counts only when it equals the item's lane"))
MAIL_FLAG = "--mail"
MAIL_LEAVES_OUT = ("--page-url", "--fetched")  # the checkout names the page, and the check reads the store itself


def command(leave_out=(), last=()):
    return " ".join(["python3 ~/.claude/skills/waiting-page/page_grant.py"] +
                    ["%s %s" % (flag, value) for flag, value, _ in CHECK_FLAGS if flag not in leave_out] + list(last))


COMMAND = command()
MAIL_COMMAND = command(MAIL_LEAVES_OUT, (MAIL_FLAG,))
COUNTED_LINE = "counted item=<id> n=<n> choice=<key> at=<time> label=<label>"
STAMP, USED = ".stamp", ".stamp.used"
# The App's bot name, as the author of the commit that adds a page mail. The author is read, as the Worker does
# (host/core.mjs); the committer is GitHub.
PAGE_BOT = "swlshiv-waiting-page[bot]"
SAME_ANSWER = ("item", "n", "at", "choice", "note")  # what makes git's answer the fetched one
WROTE_MORE = "He wrote more on the new page: read it there before you act."


class Verdict(Exception):
    def __init__(self, line, code):
        super().__init__(line)
        self.line, self.code = line, code


def not_counted(reason):
    return Verdict("not counted: " + reason, NOT_COUNTED)


def unknown(reason):
    return Verdict("unknown: " + reason, UNKNOWN)


def held(reason):
    return Verdict("held: %s: the owner confirms in words which option he meant" % reason, HELD)


def load_layout():
    """lint/layout.py, from the repo that holds this script or from the installed ~/.claude layout."""
    sys.path.insert(0, os.path.join(HERE, "..", "..", "lint"))
    sys.path.insert(1, os.path.join(os.path.expanduser("~"), ".claude", "lint"))
    import layout
    return layout


def moment(text, what):
    """An ISO timestamp as an aware datetime; not counted when it is none or has no time zone."""
    if not isinstance(text, str):
        raise not_counted("%s is not a timestamp" % what)
    try:
        when = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    except ValueError:
        raise not_counted("%s is not an ISO timestamp" % what)
    if when.tzinfo is None:
        raise not_counted("%s has no time zone: write it with Z or an offset" % what)
    return when


def read_doc(fetched, collection, item_id):
    """The one JSON object in <fetched>/<collection>/<item_id>.json, or None when the file is absent."""
    path = os.path.join(fetched, collection, item_id + ".json")
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8") as handle:
            doc = json.load(handle)
    except (OSError, ValueError) as err:
        raise unknown("%s is not readable JSON: %s" % (path, err))
    if not isinstance(doc, dict):
        raise unknown("%s is not one JSON object" % path)
    return doc


def new_fetch(parent):
    """Make an empty fetch folder under parent, and its stamp beside it; return the folder."""
    os.makedirs(parent, exist_ok=True)
    folder = os.path.realpath(tempfile.mkdtemp(prefix="page-grant-", dir=parent))
    with open(folder + STAMP, "x", encoding="utf-8") as handle:
        json.dump({"folder": folder}, handle)
    return folder


def use_stamp(fetched):
    """Use up the stamp of `fetched`, a --new-fetch folder no check used, and return (folder, stamp time). The first
    step of every check, so any verdict, even one for a wrong --root, URL or pick, uses the folder up."""
    folder = os.path.realpath(fetched)
    stamp = folder + STAMP
    if not os.path.isfile(stamp):
        if os.path.exists(folder + USED):
            raise not_counted("fetch folder already checked once: make a new one with --new-fetch and fetch again")
        raise not_counted("fetch folder has no stamp: make it with --new-fetch, then fetch into it")
    try:
        with open(stamp, encoding="utf-8") as handle:
            named = json.load(handle).get("folder")
    except (OSError, ValueError, AttributeError):
        named = None
    if named != folder:
        raise not_counted("stamp names another folder: make this one with --new-fetch, then fetch into it")
    os.replace(stamp, folder + USED)  # a rename keeps the stamp's mtime
    return folder, os.stat(folder + USED).st_mtime_ns


def prove_fresh(folder, made, item_id):
    """Not counted unless `folder` holds only this item's two docs, each no older than the stamp."""
    allowed = {"answers", "items", os.path.join("answers", item_id + ".json"), os.path.join("items", item_id + ".json")}
    for dirpath, dirnames, filenames in os.walk(folder):
        for name in dirnames + filenames:
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, folder)
            if rel not in allowed or os.path.islink(path):
                raise not_counted("fetch folder holds %s: it holds only this item's answer and item" % json.dumps(rel))
            if name in filenames and os.stat(path).st_mtime_ns < made:
                raise not_counted("%s is older than the fetch folder: it came from an earlier fetch" % rel)


NO_KEY = ("none", "overturn")  # the choices that name no option


def option_keys(item):
    options = item.get("options")
    if not isinstance(options, list):
        return []
    return [opt["key"] for opt in options if isinstance(opt, dict) and isinstance(opt.get("key"), str)]


def choice_of(item, answer, pick=None):
    """The counted choice text of a decision or a task answer; not counted when the answer is no clear one."""
    kind = item.get("kind", "decision")
    if kind == "task":
        raise not_counted("item is a task: a task answer grants no act, done or not")
    if kind != "decision":
        raise not_counted("item kind %r is neither decision nor task" % (kind,))
    keys = option_keys(item)
    choice = answer.get("choice")
    if item.get("multi") is True:
        if not isinstance(choice, list):
            raise not_counted("item takes several options and the choice is not a list")
        if not choice:
            raise not_counted("choice is an empty list")
        if len(set(map(str, choice))) != len(choice):
            raise not_counted("choice repeats a key")
        bad = [c for c in choice if not (isinstance(c, str) and c in keys)]
        if bad and pick == "+".join(map(str, choice)) and all(isinstance(c, str) and c not in NO_KEY for c in choice):
            raise held("choice holds %s, a key the item no longer holds" % json.dumps(bad[0]))
        if bad:
            raise not_counted("choice holds %s, not an option key" % json.dumps(bad[0]))
        return "+".join(choice)
    if isinstance(choice, list):
        raise not_counted("item takes one option and the choice is a list")
    if isinstance(choice, str) and choice in keys:
        return choice
    if isinstance(choice, str) and choice not in NO_KEY and choice == pick:
        raise held("choice %s is a key the item no longer holds" % json.dumps(choice))
    if choice == "none":
        raise not_counted("choice is none: it asks for new options, and the routing session judges that")
    if choice == "overturn":
        if item.get("arbiter") is True:
            return "overturn"
        raise not_counted("choice is overturn and the item is not an arbiter ruling")
    raise not_counted("choice %s is not an option key" % json.dumps(choice))


LABEL_PARTS = re.compile(r"^([A-Za-z]): (.*)$", re.S)


def moved_reason(item, answer, choice):
    """Why the answer names an option the item no longer holds at its choice key, or "" when it matches or says nothing.
    The page saves `optionId` (the id of the option picked) and `label` ("A: Red"). With `optionId` the id decides; with
    none, the label's letter must be the option's position letter and its text the option's label. An overturn names no
    option. A field of the wrong shape for the item (a list on a pick-one answer) is not read, as before."""
    if choice == "overturn":
        return ""
    options = [o for o in item.get("options") or [] if isinstance(o, dict) and isinstance(o.get("key"), str)]
    keys = choice.split("+") if item.get("multi") is True else [choice]
    ids, labels = answer.get("optionId"), answer.get("label")
    multi = item.get("multi") is True
    for at, key in enumerate(keys):
        position = next(i for i, o in enumerate(options) if o["key"] == key)
        stored = options[position]
        if "optionId" in answer:
            got = ids[at] if multi and isinstance(ids, list) and at < len(ids) else None if multi else ids
            if got != stored.get("id"):
                return "answer option id %s is not option %s's id" % (json.dumps(got), key)
            continue
        text = labels[at] if multi and isinstance(labels, list) and at < len(labels) else None if multi else labels
        if not isinstance(text, str):
            continue
        parts = LABEL_PARTS.match(text)
        if not parts or parts.group(1).lower() != chr(97 + position % 26) or parts.group(2).strip() != str(stored.get("label") or "").strip():
            return "answer label %s is not option %s's label" % (json.dumps(text), key)
    return ""


def label_of(item, answer, choice):
    """The label the counted line prints: the picked option's label, a list of them for a multi item, None for an overturn.
    json.dumps keeps it on one line and escapes quotes and newlines, so a label cannot forge a token on the line."""
    if choice == "overturn":
        return None
    labels = {opt["key"]: opt.get("label") for opt in item.get("options") or []
              if isinstance(opt, dict) and isinstance(opt.get("key"), str)}
    if item.get("multi") is True:
        return [labels.get(key) for key in answer["choice"]]
    return labels.get(choice)


def routed_close(item, answer, as_lane):
    """Rule 4's routed close: the item closed at routing, with `lane` and `home` set, and still holds this answer as
    `lastAnswer`. It counts only for the receiver on that lane: not counted when --as-lane is absent, blank or another lane."""
    last = item.get("lastAnswer")
    shaped = (item.get("status") == "closed"
              and all(isinstance(item.get(key), str) and item[key].strip() for key in ("lane", "home"))
              and item.get("arbiter") is not True
              and isinstance(last, dict) and last.get("at") == answer.get("at"))
    if not shaped:
        return False
    if as_lane is None:
        raise not_counted("item is a routed close: it counts only with --as-lane, the receiver's own lane")
    if not as_lane.strip() or as_lane.strip() != item["lane"].strip():
        raise not_counted("--as-lane %s is not the item's lane %s: a routed close counts only for the receiver on that lane"
                          % (json.dumps(as_lane), json.dumps(item["lane"])))
    return True


def check_item_id(item_id):
    if not item_id or os.sep in item_id or "/" in item_id or item_id in (".", ".."):
        raise not_counted("item id %r is not a plain id" % item_id)


def check_page(args):
    """lint/layout.py, once --root has a waiting page and --page-url, when given, names it."""
    layout = load_layout()
    try:
        entries = layout.artifacts(args.root)
    except layout.LayoutError as err:
        raise unknown("the artifacts registry cannot be read: %s" % err)
    pages = [e for e in entries if e["role"] == layout.WAITING_ROLE]
    # A repo set up through the hosted page has no entry. Only --mail may do without one: it reads the store itself,
    # while --fetched trusts docs read from a claude.ai page that the entry names.
    if not pages and not (args.mail and layout.hosted_page(args.root) is not None):
        raise unknown("%s has no waiting-page entry in its artifacts registry" % args.root)
    if args.page_url is not None and not layout.is_waiting_page_url(args.root, args.page_url):
        raise not_counted("page URL is not the registered waiting page")
    return layout


def load_store():
    """store_write, the one reader of the store; it puts hooks/ on the path."""
    sys.path.insert(0, HERE)
    import store_write
    return store_write


def same_answer(held, answer):
    return isinstance(held, dict) and all((held.get(k) or "") == (answer.get(k) or "") for k in SAME_ANSWER)


def messages_of(answer):
    """His messages on an answer, as page.html `messagesOf` reads them: `messages`, else the note."""
    found = answer.get("messages")
    if isinstance(found, list) and found:
        return [(m["text"], m.get("at")) for m in found if isinstance(m, dict) and isinstance(m.get("text"), str)]
    note = answer.get("note")
    return [(note, answer.get("at"))] if isinstance(note, str) and note.strip() else []


def wrote_more(held, answer):
    """True when git's copy holds a follow-up mark or a message that the fetched answer lacks."""
    if held.get("followup") is True and answer.get("followup") is not True:
        return True
    ours = messages_of(answer)
    return any(message not in ours for message in messages_of(held))


def is_later(answer, held):
    """True only when both `at` are readable times and the fetched answer's is the later one."""
    try:
        return moment(answer.get("at"), "answer at") > moment(held.get("at"), "git's answer at")
    except (Verdict, AttributeError):
        return False


def history_cut(store_write, root, tip, shallow, shallow_file):
    """True when a shallow clone cuts off the history of `tip`: one of its oldest commits is a shallow boundary."""
    if shallow != "true":
        return False
    with open(os.path.join(root, shallow_file), encoding="utf-8") as handle:
        boundary = set(handle.read().split())
    return bool(boundary.intersection(store_write.must(root, "unknown", ["rev-list", "--max-parents=0", tip]).split()))


def past_answers(store_write, root, tip, path):
    """Every version of `path` in the history of `tip`, parsed, in two git starts however long the history is."""
    raw = store_write.must(root, "unknown", ["log", "-m", "--full-history", "--no-renames", "--no-abbrev", "--raw",
                                             "--format=", tip, "--", path])
    shas = {row.split()[3] for row in raw.splitlines() if row.startswith(":")}
    shas = sorted(sha for sha in shas if sha.strip("0"))  # all zeros is a removal
    if not shas:
        return []
    out = store_write.must(root, "unknown", ["cat-file", "--batch"], "".join(sha + "\n" for sha in shas))
    data, at, found = out.encode("utf-8"), 0, []  # cat-file's sizes are byte counts
    for _ in shas:
        end = data.index(b"\n", at)
        size = int(data[at:end].split()[2])
        found.append(json.loads(data[end + 1:end + 1 + size]))
        at = end + 1 + size + 1
    return found


def switched_item(layout, args, answer):
    """git's item, for a repo that switched to the hosted page; a Verdict raised when the record branch holds another
    answer, took this one back, or cannot be read."""
    store_write = load_store()
    try:
        tracking = store_write.fetch_branch(args.root, layout.record_branch(args.root))
        shallow, shallow_file, tip = store_write.must(args.root, "unknown", [
            "rev-parse", "--is-shallow-repository", "--git-path", "shallow", tracking + "^{commit}"]).splitlines()
        paths = ["%s/%s/%s.json" % (store_write.WAITING_DIR, name, args.item) for name in ("answers", "items")]
        docs = store_write.read_docs(args.root, tip, paths)
        if args.item in docs["answers"]:
            there = docs["answers"][args.item]
            if not same_answer(there, answer):
                if is_later(answer, there):
                    raise not_counted("the old page holds the later answer, and the new page holds a different one: "
                                      "ask him in words which one stands")
                raise not_counted("a different or newer answer sits on the new page: answer there")
            if wrote_more(there, answer):
                args.after.append(WROTE_MORE)
        elif any(same_answer(old, answer) for old in past_answers(store_write, args.root, tip, paths[0])):
            raise not_counted("git held this answer and removed it, taken back or filed: read the item")
        elif history_cut(store_write, args.root, tip, shallow, shallow_file):
            raise unknown("the record branch's history is cut off (a shallow clone), so a taken-back answer cannot be seen")
    except store_write.Refused as refused:
        raise unknown("the record branch cannot be read: %s" % refused.detail)
    except (OSError, ValueError) as err:
        raise unknown("the record branch's history cannot be read: %s" % err)
    return docs["items"].get(args.item)


def judge(args):
    """The counted line of a --fetched check, or a Verdict raised."""
    folder, made = use_stamp(args.fetched)
    check_item_id(args.item)
    prove_fresh(folder, made, args.item)
    layout = check_page(args)
    answer = read_doc(args.fetched, "answers", args.item)
    item = None if answer is None else read_doc(args.fetched, "items", args.item)
    if answer is not None and layout.hosted_page(args.root) is not None:
        item = switched_item(layout, args, answer)
    return judge_answer(args, answer, item)


def judge_answer(args, answer, item):
    """Rules 3 to 9 on the stored answer and item, for both modes: the counted line, or a Verdict raised."""
    if answer is None:
        raise not_counted("no saved answer: relayed text is not the owner's grant")
    if item is None:
        raise not_counted("no saved item to read the answer against")

    if answer.get("item") != args.item:
        raise not_counted("answer is for item %s, not %s" % (json.dumps(answer.get("item")), args.item))
    n = answer.get("n")
    if isinstance(n, bool) or not isinstance(n, int) or n != item.get("n"):
        raise not_counted("answer n %s is not the item's n %s: the answer is for another ask" % (n, item.get("n")))
    status = item.get("status", "open")  # absent is open, as the page reads it: it hides only "closed"
    if status != "open" and not (status == "closed" and item.get("arbiter") is True and answer.get("choice") == "overturn") \
            and not routed_close(item, answer, args.as_lane):
        raise not_counted("item status is %s: only an open item takes an answer, or a closed arbiter ruling an overturn"
                          % json.dumps(status))
    if moment(answer.get("at"), "answer at") <= moment(item.get("added"), "item added"):
        raise not_counted("answer is not later than the item's added time: it predates the ask")

    choice = choice_of(item, answer, args.pick)
    if args.pick is None:
        raise not_counted("no --pick: a decision is counted only against the pick the peer relayed")
    if choice != args.pick:
        raise not_counted("page pick is %s, not %s" % (choice, args.pick))
    moved = moved_reason(item, answer, choice)
    if moved:
        raise held(moved)
    line = (COUNTED_LINE.replace("<id>", args.item).replace("<n>", str(n)).replace("<key>", choice)
            .replace("<time>", answer["at"]).replace("<label>", json.dumps(label_of(item, answer, choice))))
    note = answer.get("note")
    if note:
        line += " note=" + json.dumps(note)
    return line


def mail_parts(text, header):
    """(header match or None, body object or None) of one mail file; `header` is mail.HEADER. A take's `Taken-by:`
    line may follow the body."""
    head, _, body = text.replace("\r\n", "\n").partition("\n\n")
    body = body.lstrip()
    try:
        doc, end = json.JSONDecoder().raw_decode(body)
        if any(line and not line.startswith("Taken-by: ") for line in body[end:].splitlines()):
            doc = None
    except ValueError:
        doc = None
    return header.match(head), doc


def judge_mail(args):
    """The counted line of a --mail check, or a Verdict raised."""
    check_item_id(args.item)
    layout = check_page(args)
    store_write = load_store()
    import mail
    if not store_write.DOC_ID.fullmatch(args.item):
        raise not_counted("item id %r is not a doc id" % args.item)
    slug = mail.repo_slug(args.root)
    if not slug:
        raise unknown("%s has no origin url that names its repo" % args.root)
    addr = "repo/" + slug
    env = dict(os.environ)
    if not env.get("MAILBOX_REPO"):
        raise unknown("the mail cannot be read: MAILBOX_REPO is not set")
    try:
        mail_tip = mail.sync(env, None)  # before the record branch: a capture lands before its take
    except mail.MailError as err:
        raise unknown("the mail cannot be read: %s" % err)

    try:
        branch = layout.record_branch(args.root)
        tracking = store_write.fetch_branch(args.root, branch)
        tip = store_write.must(args.root, "unknown", ["rev-parse", "--verify", tracking + "^{commit}"]).strip()
        paths = ["%s/%s/%s.json" % (store_write.WAITING_DIR, name, args.item) for name in ("answers", "items")]
        docs = store_write.read_docs(args.root, tip, paths + [layout.PAGE_MARK])
        message = store_write.must(args.root, "unknown", ["log", "-1", "--format=%B", tip, "--", ":/" + paths[0]])
    except layout.LayoutError as err:
        raise unknown("the record branch is not known: %s" % err)
    except store_write.Refused as refused:
        raise unknown("the record branch cannot be read: %s" % refused.detail)
    mark = docs["meta"].get("page")
    if not isinstance(mark, dict) or not isinstance(mark.get("hosted"), bool):
        raise not_counted("the repo has not switched to the hosted page: its page mark holds no `hosted`")
    answer, item = docs["answers"].get(args.item), docs["items"].get(args.item)
    if answer is None:
        return judge_answer(args, answer, item)

    named = [line[len(store_write.MAIL_LINE):].strip() for line in message.splitlines()
             if line.startswith(store_write.MAIL_LINE)]
    if len(named) != 1 or not mail.safe(named[0]) or "/" in named[0]:
        raise not_counted("the store commit that last wrote the answer names no one mail on a Mail: line")
    mid = named[0]
    done, opened = "done/%s/%s.md" % (addr, mid), "mail/%s/%s.md" % (addr, mid)
    if mail_tip is None:
        raise not_counted("no %s: the mail branch is empty" % done)
    try:
        cache = mail.cache_path(env)
        if not mail.must(["ls-tree", "--name-only", mail_tip, "--", done], env, cache).strip():
            raise not_counted("no %s at the mail tip: the mail is not taken, or the page took it back" % done)
        word = "(^|[^A-Za-z0-9_.-])%s([^A-Za-z0-9_.-]|$)" % args.item.replace(".", "[.]")
        code, out, err = mail.git(["grep", "-a", "-l", "-E", "-e", word, mail_tip, "--", ":(glob)mail/%s/*" % addr], env, cache)
        if code not in (0, 1):  # 1 is no match
            raise mail.MailError(mail.reason(err))
        if code == 0:
            raise not_counted("open mail names the item: %s" % out.split()[0].partition(":")[2])
        # The mail is read as the commit that added it holds it, so the bot's name covers the text judged.
        added = mail.must(["log", "-1", "--diff-filter=A", "--no-renames", "--format=%H%n%an", mail_tip, "--", opened],
                          env, cache).splitlines()
        if len(added) != 2:
            raise not_counted("no commit added %s: the mail was never at this repo's address" % opened)
        sha, author = added
        header, body = mail_parts(mail.must(["show", "%s:%s" % (sha, opened)], env, cache), mail.HEADER)
    except mail.MailError as err:
        raise unknown("the mail cannot be read: %s" % err)

    if not header:
        raise not_counted("mail %s has no readable header" % mid)
    sender, kind = header.group(2), header.group(4)
    if kind == "undo":
        raise held("the answer was last written by undo mail %s" % mid)
    if kind != "answer":
        raise not_counted("mail %s is of kind %s, not answer" % (mid, kind))
    if not sender.startswith(store_write.PAGE_SENDER):
        raise not_counted("mail %s is from %s, not from %s" % (mid, sender, store_write.PAGE_SENDER))
    if body != answer:
        raise not_counted("the body of mail %s differs from the stored answer" % mid)
    if PAGE_BOT is not None and author != PAGE_BOT:
        raise not_counted("mail %s was added by %s, not by the App's bot" % (mid, json.dumps(author)))
    line = judge_answer(args, answer, item)
    if PAGE_BOT is None:
        raise unknown("the App's bot name is not set (PAGE_BOT is unset), so no mail answer counts")
    return line


def main(argv=None):
    parser = argparse.ArgumentParser(description="Say whether a fetched page answer is the owner's grant.")
    parser.add_argument("--new-fetch", metavar="PARENT", help="make an empty fetch folder under PARENT and print it")
    for flag, _, text in CHECK_FLAGS:
        parser.add_argument(flag, help=text)
    parser.add_argument(MAIL_FLAG, action="store_true", help="judge an answer that came as page mail; no --fetched")
    args = parser.parse_args(argv)
    if args.new_fetch is not None:
        print("fetch " + new_fetch(args.new_fetch))
        return COUNTED
    missing = [flag for flag, value in (("--root", args.root), ("--page-url", args.page_url), ("--item", args.item),
                                        ("--fetched", args.fetched))
               if value is None and not (args.mail and flag in MAIL_LEAVES_OUT)]
    if missing:
        parser.error("the check needs " + ", ".join(missing))
    if args.mail and args.fetched is not None:
        parser.error("--mail reads the store itself: give no --fetched")
    args.after = []  # the lines that follow a counted line
    try:
        line, code = (judge_mail if args.mail else judge)(args), COUNTED
    except Verdict as verdict:
        line, code = verdict.line, verdict.code
    except Exception as err:  # a crash is unknown, never a grant
        line, code = "unknown: the checker crashed: %s: %s" % (type(err).__name__, err), UNKNOWN
    print(" ".join(line.splitlines()))
    if code == COUNTED:
        for extra in args.after:
            print(extra)
    return code


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "hooks"))
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
