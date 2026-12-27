#!/usr/bin/env python3
"""PostToolUse: a republish of the waiting page writes its page-built stamp on the record branch.

The stamp is roadmap/data/meta/page-built.json, {"blob": main's page.html blob sha, "at": Central time}
(skills/waiting-page/stale_pages.py reads it). It is written only after the publish succeeded, and only for a call that
guard_pages.judge_publish reads as main's page with its data. No session writes it by hand (decision page-stale-publish).

A write that fails prints additionalContext that says so. It never refuses and never exits 2. Cost: any call that is no
waiting-page publish starts no child process and writes no file. A republish costs the reads of judge_publish, one
fetch, a commit and one push; a stamp that already names this blob adds no commit and no push.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
FAILED = ("page-built.json NOT written (%s). Write roadmap/data/meta/page-built.json on the record branch by hand: "
          "{\"blob\": \"%s\", \"at\": <now>} (decision page-stale-publish).")


def write_built(root, blob):
    """Commit and push page-built.json for `blob` to the record branch of the checkout at `root`, unless it already holds it."""
    import guard_pages
    folder = guard_pages._waiting_page_folder("store_write.py")  # glossary-ok: the name main already uses
    sys.path.insert(0, folder)
    import layout
    import local_time
    import stale_pages
    import store_write

    def build(tip):
        code, out, _said = store_write.run_git(root, ["show", "%s:%s" % (tip, stale_pages.RECORD_PATH)])
        try:
            if code == 0 and json.loads(out).get("blob") == blob:
                return None
        except (ValueError, AttributeError):
            pass  # a stamp that does not parse is written over
        text = json.dumps({"blob": blob, "at": local_time.central_iso(local_time.clock())}) + "\n"
        cache = store_write.must(root, "push", ["rev-parse", "--absolute-git-dir"]).strip()
        return store_write.mail.commit_tree(dict(os.environ, MAILBOX_CACHE=cache), tip, {stale_pages.RECORD_PATH: text},
                                            [], "page-built.json for the page republish")

    store_write.write_store(root, layout.record_branch(root), build)


def main():
    blob = "unknown"
    try:
        payload = json.load(sys.stdin)
        import guard_pages
        judged = guard_pages.judge_publish(payload["tool_input"], payload.get("cwd") or "", payload["tool_name"])
        if judged is None or judged[0] != "current" or not judged[2]:
            return
        _verdict, root, blob, _path = judged
        write_built(root, blob)
    except Exception as err:  # the publish is done: say what is missing, never fail the session
        why = " ".join(str(part) for part in getattr(err, "args", ()) if part) or type(err).__name__
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                                 "additionalContext": FAILED % (why[:200], blob)}}))


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams(stdin=True)  # the payload can hold a favicon or other non-ASCII text
    main()
