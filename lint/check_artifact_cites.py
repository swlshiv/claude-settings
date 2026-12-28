#!/usr/bin/env python3
"""Check that a record cites a claude.ai artifact as `artifact:<id>`, never by its link (decision waiting-data-in-repo).

A link breaks when a page moves to another account or org, and each record that holds one must then be found and
rewritten. The registry (the "artifacts" key of the extras file, `layout.artifacts()`) maps each id to the current
link, so a move edits one entry. This check refuses two things:

  1. a bare `claude.ai/artifact/<id>` or `claude.ai/code/artifact/<id>` link, even for a registered page and even
     inside a code fence, a span or a comment: no context makes a link safe;
  2. an `artifact:<id>` cite whose id is not in the registry.

It reads the decisions folders and the debts folders of the working tree (`record_files`; each `.md`, any depth), and every string of
each roadmap step (`roadmap/data/steps/*.json`) on origin's record branch, read by `ruled_store.step_texts`; a local
record branch that origin does not hold is not read. Briefs, handoffs and every other folder are working files and are
not read.

    python3 lint/check_artifact_cites.py [--root DIR] [--steps refuse|list]

--steps refuse (the default) treats a step like a decision. --steps list prints each find in a step as a LIST line and
leaves the exit code to the decisions and debts: the mode for a repo whose steps still hold links that triage has not
yet moved, because lanes never write the roadmap.

Exit 0: no FAIL. Exit 1: a FAIL line for each find. Exit 2: a read that could not run (git did not start or
failed, or the layout or the registry cannot be read), as `check_artifact_cites: unknown: ...`; never a pass. Cost:
one pass over the record files, and the git processes for the steps (a repository test, then the reads of `ruled_store.step_texts`), each stopped only
on a hang (decision hang-stop); no network.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "hooks"))
import layout  # noqa: E402  the one home of the registry and of every kind's path
import ruled_store  # noqa: E402  the one home of the step folder reader

BARE_LINK = re.compile(r"claude\.ai/(?:code/)?artifact/[A-Za-z0-9_-]", re.I)
CITE = re.compile(r"(?<![A-Za-z0-9_-])artifact:([A-Za-z0-9_-]+)")
FAIL, LIST = "check_artifact_cites: FAIL: ", "check_artifact_cites: LIST: "


class Unknown(Exception):
    """A read that could not run."""


def findings(text, known):
    """[(line number, what)] for each bare link and each unregistered cite in `text`."""
    found = []
    for number, line in enumerate(text.splitlines(), 1):
        if BARE_LINK.search(line):
            found.append((number, "a bare artifact link; cite it as artifact:<id> and register the page"))
        for cite in CITE.finditer(line):
            if cite.group(1) not in known:
                found.append((number, "artifact:%s is not in the artifacts registry" % cite.group(1)))
    return found


def strings(node):
    """Every string value and every key of parsed JSON `node`."""
    if isinstance(node, str):
        yield node
    elif isinstance(node, list):
        for child in node:
            yield from strings(child)
    elif isinstance(node, dict):
        for key, child in node.items():
            yield key
            yield from strings(child)


def record_files(root, kind):
    """[(path relative to root with `/`, text)] of each .md under the folders of layout kind `kind`: a repo that is not
    rolled out to the layout may keep its records at either of `layout.candidates`."""
    found = []

    def unread(err):
        if not isinstance(err, (FileNotFoundError, NotADirectoryError)):  # a folder that is not there holds no record
            raise Unknown("%s cannot be read (%s)" % (err.filename, err.strerror))

    for place in layout.candidates(root, kind):
        for folder, names, files in os.walk(os.path.join(root, *place.split("/")), onerror=unread):
            names.sort()
            for name in sorted(files):
                if name.endswith(".md"):
                    full = os.path.join(folder, name)
                    try:
                        with open(full, encoding="utf-8", errors="replace") as handle:
                            found.append((os.path.relpath(full, root).replace(os.sep, "/"), handle.read()))
                    except OSError as err:
                        raise Unknown("%s cannot be read (%s)" % (full, err.strerror))
    return found


def step_files(root, seen=None):
    """[(path, text)] of each step on origin's record branch, as `ruled_store.step_texts` reads them. [] when origin
    holds no such branch or no steps folder. Raises Unknown when the read could not run, and when `root` is no git
    repository (the reader answers "absent" for that, so a check that scanned no step would pass)."""
    code, _ = ruled_store._git(root, ["rev-parse", "--git-dir"])
    if code != 0:
        raise Unknown("%s is no git repository, or git cannot be read" % root)
    texts, state = ruled_store.step_texts(root)
    if state == "absent":
        why = ruled_store.why_unread(root)
        if why:
            raise Unknown("the steps cannot be read (%s)" % why)
        if seen is not None:
            seen["steps"] = None
        return []
    if state != "ok":
        raise Unknown("the steps cannot be read (%s)" % state)
    return sorted(texts.items())


def step_findings(text, known):
    """The finds of one step: its parsed strings, so an escape such as \\u0068 is read as the character it is. A step that
    does not parse is read as raw text, so a broken file never hides a link."""
    try:
        parsed = json.loads(text)
    except ValueError:
        return findings(text, known)
    return [(0, what) for piece in strings(parsed) for _, what in findings(piece, known)]


def check(root, steps_mode, seen=None):
    """(fail lines, list lines) for the repo at `root`. `seen`, a dict, is filled with "records", the number of
    decision and debt files read, and "steps", the number of steps read, or None when origin holds none."""
    fails, listed = [], []
    known = {entry["id"] for entry in layout.artifacts(root)}
    for kind in ("decisions", "debts"):
        found = record_files(root, kind)
        if seen is not None:
            seen["records"] = seen.get("records", 0) + len(found)
        for rel, text in found:
            fails.extend("%s%s:%d: %s" % (FAIL, rel, number, what) for number, what in findings(text, known))
    steps = step_files(root, seen)
    if seen is not None:
        seen.setdefault("steps", len(steps))
    for rel, text in steps:
        lines = ["%s: %s" % (rel, what) for _, what in step_findings(text, known)]
        if steps_mode == "refuse":
            fails.extend(FAIL + line for line in lines)
        else:
            listed.extend(LIST + line for line in lines)
    return fails, listed


def main(argv):
    ap = argparse.ArgumentParser(description="Refuse a bare claude.ai artifact link and an unregistered artifact:<id> cite.")
    ap.add_argument("--root", default=os.path.dirname(HERE), help="the repo to check (default: this checkout)")
    ap.add_argument("--steps", choices=("refuse", "list"), default="refuse", help="a find in a roadmap step is a FAIL, or only listed")
    args = ap.parse_args(argv)
    root = os.path.abspath(args.root)
    try:
        fails, listed = check(root, args.steps)
    except Unknown as err:
        print("check_artifact_cites: unknown: %s" % err)
        return 2
    except layout.LayoutError as err:
        print("check_artifact_cites: unknown: the layout cannot be read: %s" % err)
        return 2
    for line in fails + listed:
        print(line)
    return 1 if fails else 0


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv[1:]))
