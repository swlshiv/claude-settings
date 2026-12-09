"""The guard's pages family: the helpers, reasons and constants of the waiting-page rules.

guard.py is the only entry point, and it calls these checks in its fixed order. The module holds the reasons and
constants of the data-tool, page-stale, page-item-design, mockup-home and page-thread-reply rules, the loaders of the
waiting-page skill's stale_pages.py and page_check.py, the picture-check seam `_run_check_designs`, and the
`option-labels-match-chat` check (data_tool_label_hit). The rule functions that read `_question_form_module` stay in
guard.py (decision guard-split-by-family: that loader reads guard.py's own crash text, which no family module may
read). Other files reach these names through `guard`. The rule index stays in guard.py's header.
"""
# INSTALL_ID = "uninstalled"

import importlib
import os
import sys
import time

import guard_core
from guard_core import HOOKS_HOME as _HERE
from guard_core import cap_safe, record
from shared_names import DATA_TOOL


def data_tool_label_hit(item_writes, transcript_path, cwd=""):
    """(rule, matched) of rule `option-labels-match-chat` for the item writes the page rules passed: a label that
    differs from the chat question's text for its letter. It runs here, not in question_form.item_hit, because it
    reads the transcript. An unreadable transcript, or a payload with no transcript_path, is unknown: it allows
    and logs one `noted` line."""
    import question_form
    try:
        rule, matched = question_form.page_label_hit(item_writes, transcript_path, cwd)
    except Exception as err:  # page_label_hit never raises; this keeps an unexpected error from denying a write
        rule, matched = question_form.LABELS_UNKNOWN, type(err).__name__ + ": " + str(err)
    if rule == question_form.LABELS_UNKNOWN:
        record(DATA_TOOL, "noted", "option-labels-match-chat", "unknown: " + cap_safe(matched, 100))
        return "", ""
    return rule, matched


PAGE_TOOL = "Artifact"
# Rule `page-thread-reply` (decision questions-go-to-owner, "Answer on the page, not in a comment thread"). A reply into a
# comment thread on this repo's waiting page is refused; reads, watches, resolves and other artifacts pass.
PAGE_THREAD_REPLY_REASON = ("answer on the waiting page, not in a comment thread: rewrite the item the comment is about, "
                            "and say in one line in the session what changed. "
                            "(decision questions-go-to-owner, the answer goes on the page)")
PAGE_STALE_REASON = ("this file is behind main's skills/waiting-page/page.html, so a publish would put old page code on the "
                     "waiting page. Read the live page (Artifact action read), run the waiting-page skill's "
                     "stale_pages.py with `--page <saved live page> --write <out>`, and publish <out> to the same url. "
                     "(decision page-stale-publish, a waiting page behind main is not published)")
PAGE_EMPTY_REASON = ("this file's designData and roadmap blocks are the empty ones, so a republish would drop the live page's "
                     "data. Read the live page (Artifact action read), run the waiting-page skill's stale_pages.py "
                     "with `--page <saved live page> --write <out>`, and publish <out> to the same url. If <out> is "
                     "refused again, the live page is itself untouched: set the `<title>` of <out> to \"<repo> Cockpit\" "
                     "and publish it to the same url. "
                     "(decision page-stale-publish, a waiting page behind main is not published)")


def _waiting_page_folder(name):
    """The waiting-page skill folder that holds `name`: the one beside this hooks folder, else the config
    folder's copy. None when neither does."""
    for folder in (os.path.join(_HERE, "..", "skills", "waiting-page"),
                   os.path.join(guard_core.config_dir(), "skills", "waiting-page")):
        if os.path.isfile(os.path.join(folder, name)):
            return folder
    return None


def _stale_pages_module():
    """stale_pages.py from the skill folder beside this hooks folder, else the config folder's copy; None
    when neither exists. Loaded here and not at the top, so a call that is no waiting-page publish
    never pays for it."""
    folder = _waiting_page_folder("stale_pages.py")
    if folder is None:
        return None
    if folder not in sys.path:
        sys.path.insert(0, folder)  # stale_pages imports splice from its own folder
    return importlib.import_module("stale_pages")


# One deadline for every pictured item of one call, under the guard hook's timeout (row `command-hook-timeout`). A run never outlasts what is left of it.
PAGE_ITEM_DESIGN_BATCH_SECONDS = 45
_design_deadline = [None]  # time.monotonic() of the deadline of the call being judged; read by _run_check_designs
PAGE_ITEM_DESIGN_FIX = " (decision page-item-design, a waiting item's design picture is checked when the item is written). Republish the design (the waiting-page skill, \"Add a design\"), then write the item again."


def _page_check_module():
    """skills/waiting-page/page_check.py, the one home of the picture check, or None when it is not found."""
    folder = _waiting_page_folder("page_check.py")
    if folder is None:
        return None
    if folder not in sys.path:
        sys.path.insert(0, folder)
    return importlib.import_module("page_check")


def _run_check_designs(page_file, item):
    """(code, text) from the checker on `item` (a dict) against `page_file`: code 0 pass, 1 miss with the page's
    sentence as text, 3 unknown with the reason as text. The seam of the guard; skills/waiting-page/page_check.py
    is the one home that starts node, and this call only sets the cap from the call's deadline."""
    page_check = _page_check_module()
    if page_check is None:
        return 3, "page_check.py not found"
    cap = page_check.CHECK_DESIGNS_CAP
    if _design_deadline[0] is not None:
        cap = max(1.0, min(cap, _design_deadline[0] - time.monotonic()))
    return page_check.run_check_designs(page_file, item, cap)


MOCKUP_HOME_FIX = " (decision mockup-home, a mockup kept off the repo is gone with the machine or the account that holds it)"
