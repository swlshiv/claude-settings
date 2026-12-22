"""Fixture suite for view.py: the generated view file the phone page reads, `waiting/view.json`.

Run: python3 skills/waiting-page/test_view.py

The contract the cases hold. The view carries exactly today's set, no more and no less.
  build_view(store_dir) -> bytes. store_dir is the waiting copy: one folder per collection, each doc a `<doc id>.json`.
  Kept items: every item whose status is not "closed"; every ruling (status "closed" with arbiter true), with or without a
    closed time and whether read or not; every closed line not yet read (status "closed", not a ruling, a parseable
    `closed` time, and not read).
  Read is the page's own definition (the page's isRead): a `dismissed` time, and no `replied` time later than it. A closed
    item with no parseable `closed` time counts as read, so it is dropped.
  answers and receipts: only those whose doc id is a kept item id. groups, asks and meta.page: whole.
  meta: {"page": the meta/page doc, "lastSend": the stored `at` text of the latest Send}. A Send is an answer's `at` or an
    item's `lastAnswer.at`, over every doc in the store, closed and dropped ones included. The spec names no other form
    of lastSend than the stored text, so the cases pin that text.
  Canonical text: export_page.canonical (sorted keys, two-space indent, a final newline). No build time, no file times.

Not pinned here: whether `changed N` counts view.json. The export cases in test_export_page.py hold the commit side.
"""
import datetime
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
VIEW = os.path.join(HERE, "view.py")
LINT = os.path.realpath(os.path.join(HERE, "..", "..", "lint"))
sys.path.insert(0, LINT)
sys.path.insert(0, HERE)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (the one home, lint/_test_temp.py)
import export_page  # noqa: E402  the store's own canonical text: the view must be that text of its data

BASE = datetime.datetime(2026, 12, 1, 0, 0)  # the fixture's clock: a fixed base, never the machine's time
COLLECTIONS = export_page.COLLECTIONS  # test_export_page.py pins these equal to lint/layout.py WAITING_COLLECTIONS
VIEW_KEYS = {"v", *COLLECTIONS}  # the cases below name each collection, and the keys case pins the count at seven
META = {"title": "Queue", "version": 1}
RUN_FOLDER = None


def setUpModule():
    global RUN_FOLDER
    RUN_FOLDER = _test_temp.run_folder()


def tearDownModule():
    shutil.rmtree(RUN_FOLDER, ignore_errors=True)  # test-temp-standard: teardown removes the run folder


def at(minutes):
    """A stored time: ISO UTC with a trailing Z, `minutes` after the fixture's base."""
    return (BASE + datetime.timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")


def key(n):
    """The doc id of item n. The page's own items carry their doc id in `id`, so the fixtures do too."""
    return "item-%04d" % n


def doc(n, status, **changes):
    """An item shaped as the page's items are, with synthetic values."""
    # copy-of: skills/waiting-page/test_export_page.py: this item has no lastAnswer and its own status and times
    found = {"id": key(n), "n": n, "kind": "decision", "status": status, "title": "Item %d" % n, "added": at(n)}
    found.update(changes)
    return found


def open_item(n, **changes):
    return doc(n, "open", **changes)


def closed_line(n, **changes):
    """A closed item with a closed time and no read mark: a line nobody has read yet."""
    found = doc(n, "closed", closed=at(n + 1))
    found.update(changes)
    return found


def read_line(n, **changes):
    """A closed line the owner marked read after it closed, and the writer has not replied since."""
    return closed_line(n, dismissed=at(n + 2), **changes)


def ruling(n, **changes):
    """An arbiter ruling: a closed item with `arbiter` true. No closed time unless a change gives one."""
    found = doc(n, "closed", arbiter=True)
    found.update(changes)
    return found


def answer(n, when=None):
    """The answer to item n, keyed by the item's doc id. Its `at` is the Send time."""
    return {"item": key(n), "pick": "a", "note": "Synthetic answer %d" % n, "at": when or at(n)}


def receipt(n):
    """The receipt of item n: when the writer read it and when it was filed. Synthetic times."""
    return {"read": at(n), "filed": at(n + 1)}


def dump_doc(data, key_order):
    """A doc's text on disk. key_order None is the canonical text a store keeps; "written" keeps the keys in the order the
    doc gives them, unsorted; "reversed" writes them in the reverse of that order."""
    if key_order is None:
        return export_page.canonical(data)
    if key_order == "reversed":
        data = dict(reversed(list(data.items())))
    return json.dumps(data, indent=2) + "\n"


def write_store(store, items=None, answers=None, receipts=None, asks=None, groups=None, meta=None, key_order=None):
    """A waiting copy: the six collection folders, each with the docs given for it, written in the order given. key_order
    sets the key order of each doc's text (see dump_doc)."""
    # copy-of: skills/waiting-page/export_page.py: maps each collection to its own parameter
    given = {"items": items, "answers": answers, "receipts": receipts, "asks": asks, "groups": groups, "meta": meta}
    for name in COLLECTIONS:
        folder = os.path.join(store, name)
        os.makedirs(folder, exist_ok=True)
        for doc_id, data in (given[name] or {}).items():
            with open(os.path.join(folder, doc_id + ".json"), "w", encoding="utf-8", newline="") as handle:
                handle.write(dump_doc(data, key_order))
    return store


def disk_keys(store, collection, doc_id):
    """The top-level keys of a stored doc, in the order its text gives them."""
    with open(os.path.join(store, collection, doc_id + ".json"), encoding="utf-8") as handle:
        return [name for name, _ in json.load(handle, object_pairs_hook=lambda pairs: pairs)]


def key_orders(text):
    """The key list of each JSON object in `text`, in the order the text gives the keys."""
    found = []

    def take(pairs):
        found.append([name for name, _ in pairs])
        return dict(pairs)

    json.loads(text, object_pairs_hook=take)
    return found


def mixed(reverse=False):
    """One store's docs: open items, kept and dropped closed items, a ruling, answers, a receipt, groups, asks and meta.
    `reverse` gives the same docs in the reverse insertion order, so a store written from it lists its files the other way."""
    def order(found):
        return dict(reversed(list(found.items()))) if reverse else found
    # copy-of: skills/waiting-page/export_page.py: each collection has its own fixture docs
    return {
        "items": order({key(1): open_item(1), key(2): open_item(2), key(3): closed_line(3), key(4): read_line(4),
                        key(5): ruling(5, closed=at(6))}),
        "answers": order({key(1): answer(1), key(4): answer(4)}),
        "receipts": order({key(1): receipt(1), key(4): receipt(4)}),
        "groups": order({"grp-0001": {"name": "Group 1", "items": [key(1), key(4)]}}),
        "asks": order({"ask-0001": {"question": "Which option?", "item": key(4)}}),
        "meta": order({"page": META}),
    }


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=RUN_FOLDER)  # test-temp-standard: never the system temp dir
        self.addCleanup(self.tmp.cleanup)
        self.store = os.path.join(self.tmp.name, "waiting")

    def view_module(self):
        """view.py loaded from its path. Each case reaches the builder before it asserts on the builder's output."""
        if not os.path.isfile(VIEW):
            self.fail("view.py does not exist at %s, so there is no build_view to run" % VIEW)
        spec = importlib.util.spec_from_file_location("view_under_test", VIEW)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertTrue(callable(getattr(module, "build_view", None)), "view.py has no build_view(store_dir) function")
        return module

    def build(self, store=None):
        """The view's bytes for `store`, the fixture's store by default. The contract says bytes."""
        out = self.view_module().build_view(store or self.store)
        self.assertIsInstance(out, bytes, "build_view must return bytes, not %s" % type(out).__name__)
        return out

    def view_of(self, store=None):
        return json.loads(self.build(store).decode("utf-8"))


class Filter(Base):
    def test_an_open_item_is_kept_as_its_doc_is_written(self):
        write_store(self.store, items={key(1): open_item(1)})
        view = self.view_of()
        self.assertIn(key(1), view["items"], "an open item is not in the view")
        self.assertEqual(view["items"][key(1)], open_item(1), "the view changed the open item's doc")

    def test_a_ruling_is_kept_with_or_without_a_closed_time_and_whether_read_or_not(self):
        write_store(self.store, items={key(1): ruling(1, closed=at(2), dismissed=at(3)), key(2): ruling(2)})
        self.assertEqual(sorted(self.view_of()["items"]), [key(1), key(2)], "a ruling is dropped from the view")

    def test_a_closed_line_not_yet_read_is_kept(self):
        write_store(self.store, items={key(3): closed_line(3)})
        self.assertIn(key(3), self.view_of()["items"], "a closed line nobody has read is not in the view")

    def test_a_closed_line_marked_read_is_dropped(self):
        write_store(self.store, items={key(4): read_line(4)})
        self.assertNotIn(key(4), self.view_of()["items"], "a closed line the owner marked read is still in the view")

    def test_a_read_line_the_writer_replied_to_after_the_read_is_kept(self):
        write_store(self.store, items={key(5): closed_line(5, dismissed=at(6), replied=at(8))})
        self.assertIn(key(5), self.view_of()["items"], "a line the writer replied to after the read is not back in the view")

    def test_a_reply_older_than_the_read_leaves_the_line_read(self):
        write_store(self.store, items={key(9): closed_line(9, dismissed=at(12), replied=at(10))})
        self.assertNotIn(key(9), self.view_of()["items"], "a reply older than the read brings the line back")

    def test_a_closed_item_with_no_closed_time_is_dropped(self):
        write_store(self.store, items={key(6): doc(6, "closed")})
        self.assertNotIn(key(6), self.view_of()["items"], "a closed item with no closed time is in the view; the page reads it as read")

    def test_an_answer_of_a_dropped_item_is_dropped_and_a_kept_items_answer_stays(self):
        write_store(self.store, items={key(7): read_line(7), key(8): open_item(8)},
                    answers={key(7): answer(7), key(8): answer(8)})
        view = self.view_of()
        self.assertNotIn(key(7), view["items"], "scope: the read line is in the view, so the answer case tests nothing")
        self.assertNotIn(key(7), view["answers"], "the answer of a dropped item is in the view")
        self.assertIn(key(8), view["answers"], "the answer of a kept item is not in the view")

    def test_a_receipt_of_a_dropped_item_is_dropped_and_a_kept_items_receipt_stays(self):
        write_store(self.store, items={key(7): read_line(7), key(8): open_item(8)},
                    receipts={key(7): receipt(7), key(8): receipt(8)})
        view = self.view_of()
        self.assertNotIn(key(7), view["items"], "scope: the read line is in the view, so the receipt case tests nothing")
        self.assertNotIn(key(7), view["receipts"], "the receipt of a dropped item is in the view")
        self.assertIn(key(8), view["receipts"], "the receipt of a kept item is not in the view")

    def test_groups_asks_and_the_page_meta_are_copied_whole(self):
        groups = {"grp-0001": {"name": "Group 1", "items": [key(7), key(8)]}}
        asks = {"ask-0001": {"item": key(7), "question": "Which option?"}}  # names a dropped item: still copied whole
        write_store(self.store, items={key(7): read_line(7), key(8): open_item(8)}, groups=groups, asks=asks,
                    meta={"page": META})
        view = self.view_of()
        self.assertEqual(view["groups"], groups, "a group is not copied whole")
        self.assertEqual(view["asks"], asks, "an ask is not copied whole")
        self.assertEqual(view["meta"]["page"], META, "the page's meta doc is not copied whole")


class LastSend(Base):
    def test_last_send_is_the_latest_send_even_when_its_item_is_closed_and_dropped(self):
        items = {key(10): open_item(10, lastAnswer={"at": at(100), "note": "Synthetic"}),
                 key(11): read_line(11, lastAnswer={"at": at(900), "note": "Synthetic"})}
        write_store(self.store, items=items, meta={"page": META})
        view = self.view_of()
        self.assertNotIn(key(11), view["items"], "scope: the latest Send's item is kept, so the case tests no dropped item")
        self.assertEqual(view["meta"]["lastSend"], at(900), "lastSend is not the latest Send over the whole store")

    def test_last_send_counts_an_answer_of_a_dropped_item(self):
        items = {key(12): read_line(12, lastAnswer={"at": at(100), "note": "Synthetic"}),
                 key(13): open_item(13, lastAnswer={"at": at(200), "note": "Synthetic"})}
        write_store(self.store, items=items, answers={key(12): answer(12, when=at(800))}, meta={"page": META})
        view = self.view_of()
        self.assertNotIn(key(12), view["answers"], "scope: the answer of a dropped item is in the view, so the case tests nothing")
        self.assertEqual(view["meta"]["lastSend"], at(800), "lastSend leaves out the answer of a dropped item")


class Canonical(Base):
    def test_two_builds_of_one_store_are_byte_identical_whatever_the_file_times(self):
        docs = mixed()
        write_store(self.store, **docs)
        self.set_file_times(1000000000)
        first = self.build()
        self.set_file_times(1500000000)
        second = self.build()
        self.assertEqual(first, second, "the view changed between two builds of one store, with only the file times changed")

    def test_the_view_is_the_canonical_text_of_its_own_data(self):
        write_store(self.store, **mixed())
        raw = self.build().decode("utf-8")
        self.assertEqual(raw, export_page.canonical(json.loads(raw)),
                         "the view is not sorted keys, two-space indent and a final newline")

    def test_the_order_on_disk_does_not_change_the_view_and_its_keys_come_out_sorted(self):
        write_store(self.store, key_order="written", **mixed())
        reversed_store = os.path.join(self.tmp.name, "reversed")
        write_store(reversed_store, key_order="reversed", **mixed(reverse=True))
        for collection, doc_id in (("items", key(1)), ("answers", key(1)), ("asks", "ask-0001")):
            written = disk_keys(self.store, collection, doc_id)
            self.assertNotEqual(written, sorted(written), "scope: %s/%s has its keys sorted on disk, so the case tests nothing"
                                % (collection, doc_id))
            self.assertEqual(disk_keys(reversed_store, collection, doc_id), list(reversed(written)),
                             "scope: %s/%s is not written in the reverse key order" % (collection, doc_id))
        first, second = self.build(), self.build(reversed_store)
        self.assertEqual(first, second, "the view depends on the order the keys are written in on disk")
        orders = key_orders(first.decode("utf-8"))
        self.assertIn(set(open_item(1)), [set(found) for found in orders], "scope: the view's text holds no item doc to check")
        unsorted = [found for found in orders if found != sorted(found)]
        self.assertEqual(unsorted, [], "an object in the view's text has its keys out of sorted order")

    def test_the_view_has_the_seven_keys_the_spec_names_and_the_two_meta_keys(self):
        write_store(self.store, **mixed())
        view = self.view_of()
        self.assertEqual(len(VIEW_KEYS), 7, "scope: the store no longer has the spec's six collections")
        self.assertEqual(set(view), VIEW_KEYS, "the view's top-level keys are not the spec's")
        self.assertEqual(view["v"], 1, "the view's version is not 1")
        self.assertEqual(set(view["meta"]), {"page", "lastSend"}, "meta does not hold page and lastSend")

    def set_file_times(self, stamp):
        for root, _dirs, files in os.walk(self.store):
            for name in files:
                os.utime(os.path.join(root, name), (stamp, stamp))


class States(Base):
    def test_an_empty_store_builds_an_empty_view_with_its_shape(self):
        write_store(self.store)
        view = self.view_of()
        self.assertEqual(set(view), VIEW_KEYS, "an empty store builds no view of the spec's shape")
        for name in ("items", "answers", "receipts", "asks", "groups"):
            self.assertEqual(view[name], {}, "an empty store's %s is not empty" % name)

    def test_a_store_of_1100_items_keeps_the_open_items_rulings_and_unread_lines_and_their_docs(self):
        items, answers, receipts = {}, {}, {}
        for n in range(1, 1101):
            if n <= 700:
                found = open_item(n)  # kept
            elif n <= 850:
                found = read_line(n)  # dropped: read
            elif n <= 950:
                found = closed_line(n)  # kept: not read
            elif n <= 1000:
                found = ruling(n, closed=at(n))  # kept: a ruling
            else:
                found = doc(n, "closed")  # dropped: no closed time, so read
            items[key(n)] = found
            answers[key(n)] = answer(n)
            receipts[key(n)] = receipt(n)
        write_store(self.store, items=items, answers=answers, receipts=receipts, meta={"page": META})
        want = {key(n) for n in list(range(1, 701)) + list(range(851, 1001))}
        view = self.view_of()
        self.assertEqual(set(view["items"]), want, "the 1,100-item store's kept items are not the open items, rulings and unread lines")
        self.assertEqual(set(view["answers"]), want, "the answers kept are not the answers of the kept items")
        self.assertEqual(set(view["receipts"]), want, "the receipts kept are not the receipts of the kept items")


if __name__ == "__main__":
    unittest.main()
