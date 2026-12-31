"""The `Step:` lines of a pull request body, the one reader of them (decision stalled-steps).

    Step: <id> done: <check that proves it> [covers #N]
    Step: <id> left <session, owner or trial>: <what remains>
    Step: none: <why>

The body reads as body_paragraphs (lint/check_silent_undo.py) reads it, every paragraph: fenced blocks and <!-- -->
comments drop out. A line starts `Step:` with at most three spaces before it (more is a code block).
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "hooks"))
sys.path.insert(0, str(ROOT / "lint"))
try:
    from check_silent_undo import body_paragraphs  # noqa: E402  the one home of how a PR body reads
finally:
    sys.path.remove(str(ROOT / "lint"))

LINE = re.compile(r"^ {0,3}Step:")
ID = r"(?!none\b(?![.-]))(?P<id>[\w.-]+)"
FORMS = (
    ("done", re.compile(r"Step: %s done: (?!covers #\d+$)(?P<text>\S.*?)(?: covers #(?P<covers>\d+))?" % ID)),
    ("left", re.compile(r"Step: %s left (?P<who>session|owner|trial): (?P<text>\S.*)" % ID)),
    ("none", re.compile(r"Step: none: (?P<text>\S.*)")),
)


def parse(body):
    """(lines, bad): one {"id", "kind", "who", "text", "covers"} for each valid line, in body order, and each `Step:`
    line that has none of the forms."""
    lines, bad = [], []
    for paragraph in body_paragraphs(body or ""):
        for raw in paragraph.splitlines():
            if not LINE.match(raw):
                continue
            text = raw.strip()
            for kind, form in FORMS:
                hit = form.fullmatch(text)
                if hit:
                    found = hit.groupdict()
                    covers = found.get("covers")
                    lines.append({"id": found.get("id"), "kind": kind, "who": found.get("who"), "text": found["text"],
                                  "covers": int(covers) if covers else None})
                    break
            else:
                bad.append(text)
    return lines, bad
