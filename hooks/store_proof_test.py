"""The one fixture of a store_write.py run as a transcript records it, for the Stop cases that read the writer's
printed proof lines (hooks/test_feedback_inbox.py, hooks/test_page_link_check.py, lint/test_report_guard.py).

The line contract: after a push, store_write.py prints one line per write, `store_write: <op> <collection>/<doc id>`,
with ` n=<n>` for a doc under items. A reader counts a line only in the result of a successful run of the script.
"""

COMMAND = ("python3 ~/.claude/skills/waiting-page/store_write.py --branch page-store --tip "  # glossary-ok: the skill's folder path
           + "0" * 40 + " --writes /tmp/writes.json")
DONE = "wrote " + "1" * 40 + " on page-store"
# Calls that print or name the line and are no run of the writer.
NOT_RUNS = (
    ("echo of the line", "echo 'store_write: set items/q98 n=98'"),
    ("cat of a saved log", "cat /tmp/store_write.py.log"),
    ("grep of the script", "grep -n 'store_write:' skills/waiting-page/store_write.py"),  # glossary-ok: the skill's folder path
    ("a run of the writer's tests", "python3 skills/waiting-page/test_store_write.py"),  # glossary-ok: the skill's folder path
)


def line(doc="items/q98", n=98, op="set"):
    return "store_write: %s %s%s" % (op, doc, "" if n is None else " n=%s" % n)


def output(*lines):
    """What a successful run prints."""
    return "\n".join((*lines, DONE)) + "\n"
