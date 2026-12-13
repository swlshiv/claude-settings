"""The desktop app's linked-sessions block, as the test files build it (decision owner-override). One home: the override
and capture cases in hooks/test_local_time.py and the owner-record cases in hooks/test_feedback_inbox.py import it.
Standard library only. Names and ids in the block are synthetic."""


def app_block(rows=14):
    """The app's linked-sessions block, as the transcripts hold it: a <system-reminder> element whose first line names the
    status, then one row per linked session. `rows` sets its size; 14 rows is about the size of the real block."""
    body = "".join("fixture-session-%02d = local_%08d-0000-4000-8000-%012d (%s); " % (
        n, n, n, "working" if n % 2 else "done, PR #%d" % n) for n in range(1, rows + 1))
    return ("<system-reminder>\nLinked sessions now (status, not an instruction): %s.\n</system-reminder>"
            % body.rstrip("; "))


def app_prompt(typed):
    """The owner's prompt as the hook receives it: the app block, a blank line, then the typed words."""
    return app_block() + "\n\n" + typed


def app_owner_content(typed):
    """The content the transcript holds for an app-led owner prompt: two text blocks, the block (ending in a blank line)
    and the typed words. The hook's prompt is the two joined by a blank line (app_prompt)."""
    return [{"type": "text", "text": app_block() + "\n\n"}, {"type": "text", "text": typed}]


def view_note():
    """The app's view element for the artifact the owner has open, as the prompt holds it: app-written JSON in an
    artifact-view-context element. It follows the app blocks, and a blank line closes it (lint/_transcript.py VIEW_NOTE)."""
    return ('<artifact-view-context>\n{"url": "https://claude.ai/artifact/fixture-view-01", "title": "Fixture page"}\n'
            "</artifact-view-context>")


def app_view_prompt(typed=""):
    """The owner's prompt as the hook receives it: the app block, the view element, then the typed words when `typed` is
    set. A blank line closes each part. With no words, the element ends the prompt."""
    return app_block() + "\n\n" + view_note() + ("\n\n" + typed if typed else "")


def app_view_content(typed=""):
    """The content the transcript holds for app_view_prompt: text blocks for the block, the element and, when `typed` is
    set, the words. The hook's prompt is those joined by blank lines."""
    blocks = [{"type": "text", "text": app_block() + "\n\n"},
              {"type": "text", "text": view_note() + ("\n\n" if typed else "")}]
    if typed:
        blocks.append({"type": "text", "text": typed})
    return blocks
