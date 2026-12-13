"""The session-record reader (hooks/own_session.py) on a get_session record with no `tags` key.

Tags are retired, so a record a session reads carries none. The reader must still read its id, its parent session id
and its tags: an empty list when the record has none. Before this pin the reader dropped such a record, as if no record
had been read, so a lane's parent id went unread.
"""

import json
import os
import shutil
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lint"))
import _test_temp  # noqa: E402  the one home of the run folder (decision test-temp-standard)
import own_session  # noqa: E402  the reader under test

OWN = "session_OWN00001"
PARENT = "session_PARENT01"
RUN = _test_temp.run_folder()


def use(tool_id, name):
    """An assistant line that calls the tool `name`."""
    return json.dumps({"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": tool_id, "name": name, "input": {}}]}})


def result(tool_id, text):
    """The user line that carries the text result of call `tool_id`."""
    return json.dumps({"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": tool_id, "content": [{"type": "text", "text": text}]}]}})


def record(**fields):
    """The text get_session returns: a JSON object whose ccr block holds the record, its keys as given."""
    ccr = {"id": OWN, "parent_session_id": PARENT, "title": "Lane lane-title-slug: do the task"}
    ccr.update(fields)
    return json.dumps({"ccr": ccr})


def transcript(name, text):
    """A transcript file under the run folder: one get_session call whose result is `text`."""
    folder = os.path.join(RUN, "record-reader")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name + ".jsonl")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(use("call-1", "mcp__claude-code-remote__get_session") + "\n")
        handle.write(result("call-1", text) + "\n")
    return path


def tearDownModule():
    shutil.rmtree(RUN, ignore_errors=True)


class RecordWithoutTagsKey(unittest.TestCase):
    """A record whose ccr block has no `tags` key. A record with `tags: []` is the control: it reads today."""

    def test_record_tags_reads_a_record_with_no_tags_key_as_no_tags(self):
        try:
            got = own_session.record_tags(record(), OWN)
        except Exception as exc:  # a raise is a failed read, reported as an assert
            self.fail("record_tags raised %r on a record with no tags key" % (exc,))
        self.assertEqual(got, set(), "record_tags read a record with no tags key as no record: got %r, want set()" % (got,))

    def test_own_record_reads_the_parent_of_a_record_with_no_tags_key(self):
        path = transcript("no-tags-key", record())
        try:
            tags, parent, _made = own_session.own_record_and_created(path, OWN)
        except Exception as exc:  # a raise is a failed read, reported as an assert
            self.fail("own_record_and_created raised %r on a record with no tags key" % (exc,))
        self.assertEqual(parent, PARENT, "the reader dropped the parent id of a record with no tags key: got %r" % (parent,))
        self.assertEqual(tags, [], "the reader read a record with no tags key as no tags: got %r, want []" % (tags,))

    def test_control_a_record_with_an_empty_tags_list_is_read_with_its_parent(self):
        path = transcript("empty-tags", record(tags=[]))
        tags, parent, _made = own_session.own_record_and_created(path, OWN)
        self.assertEqual(parent, PARENT, "a record with tags: [] lost its parent id: got %r" % (parent,))
        self.assertEqual(tags, [], "a record with tags: [] read other tags: got %r" % (tags,))


if __name__ == "__main__":
    unittest.main()
