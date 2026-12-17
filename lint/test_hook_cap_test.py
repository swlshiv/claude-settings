#!/usr/bin/env python3
"""Fixture tests for classify() in bin/hook-cap-test. Run: python3 lint/test_hook_cap_test.py -v

classify(lines, entries) reads a session transcript and gives each entry's tag one verdict: "whole",
"cut-at-row", "persisted" or "not-seen". Only three record kinds count: a user message, a request blob and a
hook_additional_context attachment. The model's own replies do not count, so a tail it quotes never reads as whole.

The fixtures are small synthetic transcripts built in memory: no session file, no temp folder. bin/hook-cap-test
has no .py suffix, so it is loaded through SourceFileLoader, as lint/test_ci_job.py loads bin/ci-job.
"""
import importlib.machinery
import importlib.util
import json
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "bin", "hook-cap-test")
TAG = "additionalContext-mid"  # classify reads only each entry's tag
ENTRIES = [{"tag": TAG}]
HEAD = "HEAD-%s " % TAG
TAIL = " TAILMARK-%s" % TAG
BODY = HEAD + "x" * 40  # the head with no tail after it: a cut


def load_tool():
    loader = importlib.machinery.SourceFileLoader("hook_cap_test_under_test", TOOL)
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


HCT = load_tool()


def user_line(text):
    return json.dumps({"type": "user", "message": {"role": "user", "content": text}})


def request_line(text):
    return json.dumps({"type": "api-request-blob", "message": {"messages": [{"role": "user", "content": text}]}})


def attachment_line(text):
    return json.dumps({"type": "attachment", "attachment": {"type": "hook_additional_context", "content": text}})


def assistant_line(text):
    return json.dumps({"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": text}]}})


CARRIERS = (user_line, request_line, attachment_line)


def verdict(lines):
    return HCT.classify(lines, ENTRIES)[TAG]


class ClassifyCases(unittest.TestCase):
    def test_classify_whole(self):
        for carrier in CARRIERS:
            with self.subTest(carrier=carrier.__name__):
                got = verdict([carrier(BODY + TAIL)])
                self.assertEqual(got, "whole", "a head with its tail in a model-facing record did not read as whole")

    def test_classify_cut_at_row(self):
        for carrier in CARRIERS:
            with self.subTest(carrier=carrier.__name__):
                got = verdict([carrier(BODY)])
                self.assertEqual(got, "cut-at-row", "a head with no tail did not read as cut-at-row")

    def test_classify_persisted(self):
        preview = "<persisted-output>\nOutput too large. Full output saved to a file.\n\nPreview:\n" + BODY + "\n</persisted-output>"
        got = verdict([user_line(preview)])
        self.assertEqual(got, "persisted", "a head inside a saved-file preview did not read as persisted")

    def test_classify_not_seen(self):
        cases = (
            ("empty transcript", []),
            ("other tag only", [user_line("HEAD-other-tag xxx TAILMARK-other-tag")]),
        )
        for name, lines in cases:
            with self.subTest(case=name):
                got = verdict(lines)
                self.assertEqual(got, "not-seen", "a tag in no model-facing record did not read as not-seen")

    def test_classify_ignores_model_quote(self):
        quoted = assistant_line("The hook said " + BODY + TAIL)
        with self.subTest(case="cut in a user record, whole tail quoted in a reply"):
            got = verdict([user_line(BODY), quoted])
            self.assertEqual(got, "cut-at-row", "a tail quoted in an assistant record counted as whole")
        with self.subTest(case="tail quoted in a reply, no other record"):
            got = verdict([quoted])
            self.assertEqual(got, "not-seen", "a tail quoted in an assistant record counted as seen")

    def test_classify_takes_the_strongest_record(self):
        preview = "<persisted-output>\nOutput too large. Full output saved to a file.\n\nPreview:\n" + BODY + "\n</persisted-output>"
        cases = (
            ("whole record and cut record", [user_line(BODY + TAIL), user_line(BODY)], "whole"),
            ("persisted record and cut record", [user_line(preview), user_line(BODY)], "persisted"),
            ("persisted record and whole record", [user_line(preview), request_line(BODY + TAIL)], "persisted"),
        )
        for name, lines, want in cases:
            with self.subTest(case=name):
                got = verdict(lines)
                self.assertEqual(got, want, "two records with different verdicts did not read as the strongest one")


if __name__ == "__main__":
    unittest.main()
