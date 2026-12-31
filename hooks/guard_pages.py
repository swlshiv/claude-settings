"""The guard's pages family: the pages rules, with the question-form module they load.

This module holds the waiting-page rules (`port-question`, `page-stale`, `page-item-design` and the checks beside
them: `data_tool_hit`, `page_stale_hit`, `page_design_hit`, `mockup_home_hit`), the question-form loader they call,
and the crash refusal that loader prints (decision guard-split-by-family: a rule lives in its family's module).
`hit` refuses the ArtifactData page rules. judge() in guard.py reads the other names it needs through the
loader's import.

Rule index:
  page-call-unread  deny. A page database call (shared_names.is_page_call) whose method or input shape the checks cannot
                    read (lint/_transcript.py page_call_problem). Judged before the other page rules. An override
                    lifts it. (decision page-call-one-form)
  agent-answer-write
                    deny. A call by an agent (the payload carries a non-empty agent_id) that sets, updates, str_replaces
                    or deletes a doc of the `answers` collection, alone or in a batch: a row there reads as the owner's
                    own answer. From a git checkout every artifact counts as a waiting page, save one that cwd's repo
                    registers as something else; a cwd in no checkout passes. The session's own write and every read
                    pass. An override lifts it.
                    (decision agent-no-remote-tools)
"""
import importlib
import json
import os
import sys

import guard_core
from guard_core import HOOKS_HOME as _HERE, cap_safe, record, refuse
from shared_names import DATA_TOOL, PAGE_PUBLISH_VERBS, is_page_call

PAGE_CALL_UNREAD = (
    "This page database call has a method or an input that the checks cannot read (%s), so it is refused. Send the "
    "write with db_write: `slug`, and `ops` as a list of {op, path, data}, each path `collection/doc_id` and each data "
    "an object. If the method only reads, use db_get, db_list or db_query. (decision page-call-one-form)")

AGENT_ANSWER_REASON = (
    "An agent never writes the `answers` collection of a page: a row there reads as the owner's own answer. "
    "Put the write you need in your report, and the session that spawned you decides. "
    "(decision agent-no-remote-tools, an agent writes no answer)")

# INSTALL_ID = "uninstalled"


def _family_crash_refuse():
    # A second copy of guard.py's `_print_crash_refuse`, on purpose: a family module must not import the
    # printer from guard.py (guard.py imports this module, and a guard module that fails to load must not
    # take the printer with it), and guard.py's copy must not depend on any guard module, because its load
    # failure prints it. Keep the text of both the same (decision guard-hooks-fail-closed).
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "deny",
        "permissionDecisionReason": (
            "guard-crash: the guard is missing a part and cannot judge this call, so it refuses every call, "
            "Bash and PowerShell too. Remedy: in your own terminal, not a Claude session, run "
            "install.sh from the claude-settings checkout (Windows: install.ps1), then retry. "
            "No override lifts this refusal, because the failed guard cannot check the acts that "
            "no override lifts. (decision guard-hooks-fail-closed, a guard with a missing part "
            "refuses the call)")}}))


def use_guard_home(path):
    """Set the folder this module reads `skills/waiting-page` and question_form's home from. guard.py calls it
    with its own folder: during a cloud generation switch guard.py's realpath is the new generation, while this
    module may come from the stamped one, and the rules read guard.py's folder. Parallel to
    question_form.use_hooks_home."""
    global _HERE
    _HERE = path


def _question_form_module():
    """hooks/question_form.py, told this file's folder, so a stamped copy in guard.d/<id>/ finds the install's
    lint/ and skills/. The one home of the import. A copy whose question_form will not import, or lacks
    use_hooks_home, refuses the call as guard-crash (decision install-hooks-whole): the SystemExit passes the
    `except Exception` of each page check, so none of them allows on it."""
    try:
        import question_form
        question_form.use_hooks_home(_HERE)
    except Exception as exc:
        record("", "deny", "guard-crash", cap_safe("question_form: " + type(exc).__name__ + ": " + str(exc), 200))
        _family_crash_refuse()
        sys.exit(0)
    return question_form


# ------------------------------------------------------------------ a waiting-page item states the question form
#
# hooks/question_form.py is the one home of the rules (`port-question`, `uniform-pick`, `press-link`,
# `command-in-item`, `gh-login-switch`, `task-names-check`, `task-why-cited`, `owner-judge`, `question-form`, `question-departs`, `option-letter-keys`, `option-letters-frozen`). This check runs them only for a
# write to this repo's waiting page. `option-labels-match-chat` runs after them (data_tool_label_hit): it
# reads the transcript, and starts that read only for a write that carries options.


def data_tool_judge(tool_input, cwd="", session_id=None):
    """((rule, matched), writes): data_tool_hit's verdict and the item writes it judged, for the rule that
    reads the writes again (page-item-design)."""
    question_form = _question_form_module()
    return question_form.page_item_hit(tool_input, cwd, session_id)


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


def data_tool_writer_writes(tool_input, cwd=""):
    """The item writes of this repo's waiting page that rule `page-writer-only` judges: a set, update, str_replace or delete."""
    return _question_form_module().writer_item_writes(tool_input, cwd)


def data_tool_hit(tool_input, cwd="", session_id=None):
    """(rule, matched) for the first write of a waiting item that a rule refuses, else ("", ""). The write
    filter and the page check live in hooks/question_form.py, which hooks/call_judge.py also reads."""
    return data_tool_judge(tool_input, cwd, session_id)[0]


# ------------------------------------------------------------------ only the page writer writes a page item
#
# Rule `page-writer-only` (decision session-tiers: the page writer is whoever holds `lease/triage`). guard.py calls
# page_writer_hit for a write that data_tool_writer_writes judged an item write or delete of this repo's waiting page, so a read, a
# cite, a write to another collection or another page never reaches it. No model call: one lease read, at most 4 git
# starts, only on such a write. A lane in a run with one lane passes once it holds the lease (`lease take triage`); the holder's own agents pass with it.
PAGE_WRITER_SESSION_REASON = (
    "this session is not the page writer: it does not hold the triage lease (or the lease could not be read). The page "
    "writer is whoever holds `lease/triage`. Run `~/.claude/bin/lease take triage` (it needs no relaunch and no tag) "
    "when the hat is free, or send the item to its holder (`lease show triage`). "
    "(decision page-writer-only, the page writer holds the triage lease)")


def page_writer_hit(payload, cwd=""):
    """(reason, matched) when the session of `payload` does not hold `lease/triage` under its own id
    (guard_merge._own_role_proved, the one home of that read; it fails closed on an unreadable lease), else
    ("", ""). An agent's hook session id is its parent's, so an agent of the holder passes and an agent of a
    non-holder is refused (decision session-tiers, the holder's own agents may write the page)."""
    if not isinstance(payload, dict):
        return "", ""
    import guard_merge
    session_id = payload.get("session_id") or ""
    if guard_merge._own_role_proved(payload.get("transcript_path") or "", guard_merge.RECORD_WRITER_TIER,  # glossary-ok: RECORD_WRITER_TIER is the existing name
                                    session_id, guard_merge._checkout_top(cwd)):
        return "", ""
    return PAGE_WRITER_SESSION_REASON, "session " + cap_safe(str(session_id), 40)


# ------------------------------------------------------------------ a waiting page behind main is not published
#
# Rule `page-stale` (decision page-stale-publish). A publish of this repo's waiting page from a file whose
# code is not main's skills/waiting-page/page.html is refused. The compare is skills/waiting-page/stale_pages.py
# `matches`, the one home of "current" (the designData, roadmap block and title text are ignored, so a
# page the writer's --write built passes). Main is origin/main of the checkout that holds stale_pages.py.
# Known limit: a live page that is itself untouched (placeholder title, empty blocks) is refused too; the guard cannot read the live page.
# A read, a list, an asset upload, a publish of another page, an unreadable file or an unreadable main
# is not judged: unknown allows and logs one line. A republish of main's untouched template, with its title
# and its designData and roadmap blocks all equal to main's own (stale_pages.carries_data), is refused too:
# it would drop the live page's data. A first publish, with no url, is not judged. A current page with data writes the stamp
# (stale_pages.STAMP, main's blob sha) that hooks/session_start.sh reads back.
# A cloud session publishes with the claude-artifacts tools, which name the artifact by `slug` (its id or its link).
# publish_files takes the page as the file it publishes as index.html; publish_version as `file_path` or `content`.
PAGE_TOOL = "Artifact"
PAGE_PUBLISH_VERSION = "mcp__claude-artifacts__publish_version"
PAGE_TOOLS = (PAGE_TOOL,) + tuple("mcp__claude-artifacts__" + verb for verb in PAGE_PUBLISH_VERBS)
PAGE_FILE = "index.html"
# Rule `page-thread-reply` (decision questions-go-to-owner, "Answer on the page, not in a comment thread"). A reply into a
# comment thread on this repo's waiting page is refused; reads, watches, resolves and other artifacts pass.
PAGE_THREAD_REPLY_REASON = ("answer on the waiting page, not in a comment thread: rewrite the item the comment is about, "
                            "and say in one line in the session what changed. "
                            "(decision questions-go-to-owner, the answer goes on the page)")
PAGE_STALE_REASON = ("this file is behind main's skills/waiting-page/page.html, so a publish would put old page code on the "  # glossary-ok: the skill's own folder name
                     "page. Read the live page (Artifact action read, or claude-artifacts read_file of index.html), run the waiting-page skill's "
                     "stale_pages.py with `--page <saved live page> --write <out>`, and publish <out> to the same url. "
                     "(decision page-stale-publish, a waiting page behind main is not published)")
PAGE_EMPTY_REASON = ("this file's designData and roadmap blocks are the empty ones, so a republish would drop the live page's "
                     "data. Read the live page (Artifact action read, or claude-artifacts read_file of index.html), run the page skill's stale_pages.py "
                     "with `--page <saved live page> --write <out>`, and publish <out> to the same url. If <out> is "
                     "refused again, the live page is itself untouched: set the `<title>` of <out> to \"CNS: <repo>\" "
                     "and publish it to the same url. "
                     "(decision page-stale-publish, a page behind main is not published)")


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


def _published_page(tool, tool_input):
    """(url or slug, local path or None, inline content or None) of the page a call publishes, else None."""
    content = None
    if tool == PAGE_TOOL:
        if tool_input.get("action") not in (None, "", "publish") or tool_input.get("asset") is True:
            return None
        url, path = tool_input.get("url"), tool_input.get("file_path")
    elif tool == PAGE_PUBLISH_VERSION:
        url, path, content = tool_input.get("slug"), tool_input.get("file_path"), tool_input.get("content")
    else:
        url, files = tool_input.get("slug"), tool_input.get("files")
        path = next((entry["path"] for entry in (files if isinstance(files, list) else [])
                     if isinstance(entry, dict) and isinstance(entry.get("path"), str)
                     and (entry.get("as") or os.path.basename(entry["path"])) == PAGE_FILE), None)
    path = path if isinstance(path, str) and path else None
    content = content if path is None and isinstance(content, str) else None
    if not isinstance(url, str) or not url or (path is None and content is None):
        return None
    return url, path, content


def judge_publish(tool_input, cwd, tool=PAGE_TOOL):
    """What the call publishes of this repo's waiting page: ("behind", matched), ("empty", matched), ("current", root, blob, path)
    for main's page with its data (blob is None when main's sha is unread; path is None for inline content), or None for
    any other call and any unread state. A call that is no publish leaves before any import. Writes no file. Read by
    page_stale_hit (before the call) and hooks/page_built_write.py (after it)."""
    published = _published_page(tool, tool_input)
    if published is None:
        return None
    url, path, content = published
    try:
        import contextlib
        import io
        question_form = _question_form_module()
        # A slug is a bare id or a link, so it is compared by id. The url alone is passed: given a `slug`, the call
        # below reads one that no artifact registers as the page (its db rule), and would refuse an unrelated publish.
        root = question_form.waiting_page_root({"url": url}, cwd, any_form=tool != PAGE_TOOL)  # glossary-ok: the name main already uses
        if not root:
            return None
        stale_pages = _stale_pages_module()
        if stale_pages is None:
            record(tool, "noted", "page-stale", "unknown: stale_pages.py not found")
            return None
        with contextlib.redirect_stderr(io.StringIO()):  # stale_pages says why main is unreadable; the log line does here
            import git_reads
            template = stale_pages.find_template(None, hang=git_reads.silence_window())
        if not template:
            record(tool, "noted", "page-stale", "unknown: main's page.html cannot be read")
            return None
        if path is None:
            live = content
        else:
            with open(os.path.join(cwd, path) if cwd else path, encoding="utf-8", errors="replace", newline="") as handle:
                live = handle.read()
    except OSError as err:
        record(tool, "noted", "page-stale", "unknown: " + cap_safe(str(err.strerror or err), 100))
        return None
    except Exception as err:  # a layout that cannot be read: not judged
        record(tool, "noted", "page-stale", "unknown: " + cap_safe(type(err).__name__ + ": " + str(err), 100))
        return None
    text, _source, blob = template
    if not stale_pages.normal(live):  # an empty file is unread, as stale_pages --page reads it
        record(tool, "noted", "page-stale", "unknown: the file is empty")
        return None
    if not stale_pages.matches(text, live):
        return "behind", path or url
    if not stale_pages.carries_data(text, live):
        return "empty", path or url
    return "current", root, blob, path


def page_stale_hit(tool_input, cwd, tool=PAGE_TOOL):
    """(reason, matched) when the call publishes this repo's waiting page from a file or content behind main,
    else None. Fails open: any unread state allows. An allowed current publish writes the local stamps."""
    judged = judge_publish(tool_input, cwd, tool)
    if judged is None:
        return None
    if judged[0] == "behind":
        return PAGE_STALE_REASON, judged[1]
    if judged[0] == "empty":
        return PAGE_EMPTY_REASON, judged[1]
    _verdict, root, blob, path = judged
    stale_pages = _stale_pages_module()
    if blob and not stale_pages.write_stamp(root, blob):
        record(tool, "noted", "page-stale", "unknown: the stamp cannot be written")  # glossary-ok: the stamp file of stale_pages
    # The file an item write's picture check loads (rule page-item-design): the absolute path of this publish.
    if path is not None:  # inline content leaves no file to load
        stale_pages.write_published(root, os.path.abspath(os.path.join(cwd, path) if cwd else path))
    return None


# ------------------------------------------------------------------ a design picture is checked at write
#
# Rule `page-item-design` (decision page-item-design). An ArtifactData set or update of a waiting item
# whose data carries `designs` or an option `design` runs skills/waiting-page/check_designs.mjs against the page
# file the last allowed publish stamped (stale_pages.PUBLISHED). The checker runs the page's own code, so the
# sentence a miss quotes is the page's. A miss denies. Unknown (no node, no stamp, the file gone, the checker
# unable to render, a run stopped on silence) allows and logs one `noted` line. A write with no picture starts no node.
# No total bounds the pictured items of one call (decision hang-stop). The first run stopped on silence ends the batch.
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
    sentence as text, 3 unknown with the reason as text, page_check.CHECK_HUNG unknown because the run was stopped on
    silence. The seam of the guard; skills/waiting-page/page_check.py is the one home that starts node."""
    page_check = _page_check_module()
    if page_check is None:
        return 3, "page_check.py not found"
    return page_check.run_check_designs(page_file, item)


# ------------------------------------------------------------------ a design names its file, in a mockup home
#
# Rule `mockup-home` (decision mockup-home). An ArtifactData set or update of a waiting item whose data carries `designs`
# is denied when a design has no `file`, or a `file` outside the repo's design folder (lint/layout.py mockup_home_problem;
# a machine-home path is outside it). It judges the path's shape only, so it reads no file, asks no origin and starts no
# node; the roadmap build checks that origin holds the file. It runs before `page-item-design`. An item that is closed or
# has no `designs` is not judged. An unreadable layout allows and logs one `noted` line.
MOCKUP_HOME_FIX = " (decision mockup-home, a mockup kept off the repo is gone with the machine or the account that holds it)"


def mockup_home_hit(writes, tool_input, cwd):
    """(reason, matched) for the first `designs` entry of `writes` with no `file` or a refused one, else None.
    Fails open on any unread state."""
    question_form = _question_form_module()
    try:
        root = question_form.waiting_page_root(tool_input, cwd)
        found = question_form.design_file_problems(writes, root) if root else []
    except Exception as err:
        record(DATA_TOOL, "noted", "mockup-home", "unknown: " + cap_safe(type(err).__name__ + ": " + str(err), 100))
        return None
    if not found:
        return None
    doc_id, slug, problem = found[0]
    return "design " + cap_safe(slug, 40) + ": " + problem + MOCKUP_HOME_FIX, "item " + cap_safe(str(doc_id or "?"), 40)


def page_design_hit(writes, tool_input, cwd):
    """(reason, matched) for the first write in `writes` whose picture the page would refuse, else None. A write
    with no picture leaves before the record is read. A set is judged whole. An update is judged only when it
    carries both `options` and `designs`: the checker needs the other half, which the write does not hold, so a
    partial update is allowed with one noted line. A run stopped on silence ends the batch. Fails open on any unread
    state."""
    question_form = _question_form_module()
    pictured = []
    for op, doc_id, data in question_form.design_writes(writes):
        if op == "update" and not (data.get("options") and data.get("designs")):
            record(DATA_TOOL, "noted", "page-item-design",
                   "partial: an update of item %s carries only %s, so its picture is not checked"
                   % (cap_safe(str(doc_id or data.get("id") or "?"), 40), "options" if data.get("options") else "designs"))
            continue
        pictured.append((doc_id, data))
    if not pictured:
        return None
    try:
        root = question_form.waiting_page_root(tool_input, cwd)
        stale_pages = _stale_pages_module()
        if stale_pages is None:
            record(DATA_TOOL, "noted", "page-item-design", "unknown: stale_pages.py not found")
            return None
        page_file = stale_pages.read_published(root) if root else None
    except Exception as err:
        record(DATA_TOOL, "noted", "page-item-design", "unknown: " + cap_safe(type(err).__name__ + ": " + str(err), 100))
        return None
    if not page_file or not os.path.isfile(page_file):
        record(DATA_TOOL, "noted", "page-item-design",
               "unknown: " + ("no published page stamped" if not page_file else "the stamped page file is gone"))
        return None
    try:
        page_check = _page_check_module()
    except Exception as err:
        record(DATA_TOOL, "noted", "page-item-design", "unknown: " + cap_safe(type(err).__name__ + ": " + str(err), 100))
        return None
    if page_check is None:
        record(DATA_TOOL, "noted", "page-item-design", "unknown: page_check.py not found")
        return None

    for index, (doc_id, data) in enumerate(pictured):
        try:
            code, text = _run_check_designs(page_file, dict(data, id=doc_id or data.get("id") or "item"))
        except Exception as err:
            code, text = 3, type(err).__name__ + ": " + str(err)
        if code == 1:
            return text + PAGE_ITEM_DESIGN_FIX, "item " + str(doc_id or data.get("id") or "?")
        if code == page_check.CHECK_HUNG:
            record(DATA_TOOL, "noted", "page-item-design",
                   "unknown: %s, %d item(s) after it not checked" % (cap_safe(text, 100), len(pictured) - index - 1))
            break
        if code != 0:
            record(DATA_TOOL, "noted", "page-item-design", "unknown: " + cap_safe(text, 100))
    return None


# ------------------------------------------------------------------ the page rules' refusals
#
# The dispatcher calls this for every judged call (decision guard-split-by-family), so a new page rule
# needs no line of guard.py.
def hit(call):
    """Refuse an ArtifactData write that a page rule refuses."""
    payload, tool, tool_input, cwd = call.payload, call.tool, call.tool_input, call.cwd
    sent_tool, sent_input = payload.get("tool_name"), payload.get("tool_input")  # the call as sent, before the mapping
    if is_page_call(sent_tool, sent_input):
        try:
            problem = guard_core.transcript_module().page_call_problem(sent_tool, sent_input)
        except ImportError:  # no lint/: the desktop tool is judged as before; judge() already failed for every other name
            problem = ""
        if problem:
            refuse(tool, "deny", "page-call-unread", PAGE_CALL_UNREAD % problem, problem)
    if tool == DATA_TOOL and payload.get("agent_id"):
        answer = _question_form_module().agent_answer_write(tool_input, cwd)
        if answer:
            refuse(tool, "deny", "agent-answer-write", AGENT_ANSWER_REASON, cap_safe(answer, 60))
    if tool == DATA_TOOL:
        import override  # the writer's record id (cse_<x> read as session_<x>); the payload's id is a local UUID
        (rule, matched), item_writes = data_tool_judge(tool_input, cwd, override.remote_session_id())
        if data_tool_writer_writes(tool_input, cwd):  # an item write or delete of this repo's waiting page: only the page writer makes one
            not_writer = page_writer_hit(payload, cwd)
            if not_writer[0]:
                refuse(tool, "deny", "page-writer-only", not_writer[0], not_writer[1])
        if not rule and item_writes:
            rule, matched = data_tool_label_hit(item_writes, payload.get("transcript_path"), cwd)
        if rule:
            question_form = _question_form_module()
        # One literal refuse() per rule: lint/rule_audit.py reads only string-literal rule ids.
        if rule == "parked-line-id":
            refuse(tool, "deny", "parked-line-id", question_form.PAGE_REASONS["parked-line-id"], matched)
        if rule == "port-question":
            refuse(tool, "deny", "port-question", question_form.PAGE_REASONS["port-question"], matched)
        if rule == "uniform-pick":
            refuse(tool, "deny", "uniform-pick", question_form.PAGE_REASONS["uniform-pick"], matched)
        if rule == "press-link":
            refuse(tool, "deny", "press-link", question_form.PAGE_REASONS["press-link"], matched)
        if rule == "command-in-item":
            refuse(tool, "deny", "command-in-item", question_form.PAGE_REASONS["command-in-item"], matched)
        if rule == "gh-login-switch":
            refuse(tool, "deny", "gh-login-switch", question_form.PAGE_REASONS["gh-login-switch"], matched)
        if rule == "task-names-check":
            refuse(tool, "deny", "task-names-check", question_form.PAGE_REASONS["task-names-check"], matched)
        if rule == "task-why-cited":
            refuse(tool, "deny", "task-why-cited", question_form.PAGE_REASONS["task-why-cited"], matched)
        if rule == "owner-judge":
            refuse(tool, "deny", "owner-judge", question_form.PAGE_REASONS["owner-judge"], matched)
        if rule == "option-letter-keys":
            refuse(tool, "deny", "option-letter-keys", question_form.PAGE_REASONS["option-letter-keys"], matched)
        if rule == "option-letters-frozen":
            refuse(tool, "deny", "option-letters-frozen", question_form.PAGE_REASONS["option-letters-frozen"], matched)
        if rule == "rework-off-page":
            refuse(tool, "deny", "rework-off-page", question_form.PAGE_REASONS["rework-off-page"], matched)
        if rule == "question-form":
            refuse(tool, "deny", "question-form", question_form.PAGE_REASONS["question-form"], matched)
        if rule == "question-departs":
            refuse(tool, "deny", "question-departs", question_form.PAGE_REASONS["question-departs"] + " (%s)" % matched, matched)
        if rule == "item-field-rendered":
            if str(matched).endswith(question_form.PAGE_ONLY_MARK):
                refuse(tool, "deny", "item-field-rendered", question_form.PAGE_REASONS["item-field-page-only"], matched)
            if str(matched).endswith(question_form.N_MARK):
                refuse(tool, "deny", "item-field-rendered", question_form.n_lead(matched) + question_form.PAGE_REASONS["item-n-number"], matched)
            refuse(tool, "deny", "item-field-rendered", question_form.PAGE_REASONS["item-field-rendered"], matched)
        if rule == "stops-named-in-holds":
            refuse(tool, "deny", "stops-named-in-holds", question_form.PAGE_REASONS["stops-named-in-holds"], matched)
        if rule == "item-placed":
            refuse(tool, "deny", "item-placed", question_form.n_lead(matched) + question_form.PAGE_REASONS["item-placed"], matched)
        if rule == "item-home-step":
            refuse(tool, "deny", "item-home-step", question_form.PAGE_REASONS["item-home-step"], matched)
        if rule == "question-checked-with-repo":
            refuse(tool, "deny", "question-checked-with-repo", question_form.PAGE_REASONS["question-checked-with-repo"], matched)
        if rule == "option-labels-match-chat":
            refuse(tool, "deny", "option-labels-match-chat", question_form.PAGE_REASONS["option-labels-match-chat"], matched)
        if item_writes:
            unhomed = mockup_home_hit(item_writes, tool_input, cwd)
            if unhomed:
                refuse(tool, "deny", "mockup-home", unhomed[0], unhomed[1])
            unseen = page_design_hit(item_writes, tool_input, cwd)
            if unseen:
                refuse(tool, "deny", "page-item-design", unseen[0], unseen[1])
