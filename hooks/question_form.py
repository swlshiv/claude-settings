#!/usr/bin/env python3
"""The one question form and the one guard for both places a session asks the owner a question: the
chat question box (AskUserQuestion) and a write of a waiting-page item (ArtifactData). Decision
question-form holds the ruling; rule `style-question-form` holds the text.

    chat_hit(tool_input) -> (rule, matched)   an AskUserQuestion input; judges each question with 2+ options
    item_hit(op, entry, cwd) -> (rule, matched)   one waiting-page write: set, update or str_replace

("", "") is a pass. Both, and a reply's Input Needed item (reply_form_hit), judge one record, a QuestionRecord. hooks/call_judge.py calls chat_hit and page_item_hit; hooks/guard_pages.py data_tool_hit calls
page_item_hit, which filters the ArtifactData writes by collection and url and then calls item_hit; a write to another page gets only the check for an option keyed none. Nothing here writes a file. The only processes it starts are the git reads of past_rulings (the roadmap step notes, and the ruled store: one ls-tree, one cat-file, and one more when an entry names `lands_in`), for a caller that makes a model call anyway, and, for rule `item-home-step`, the two git starts that read the roadmap steps for an open decision or task added after HOME_CUTOFF.

    past_rulings(text, repo_root) -> (candidates, unknown)   the decision, debt and step rulings the judge reads
    named_rulings(text, ids)      -> ids named by a `Based on (ruling):` line: the code allow of item 8
    ruling_time(candidates, id), ruling_decides(candidates, id)   the cited ruling's own date and one sentence, from its listed line
    split_questions(text, starts) -> one piece of text per question, its Based on lines kept with it
    labels_block(questions)       -> the units under the labels Q1, Q2, ... that code gives the judge (the judge never counts)
    past_ruling_text(reason, ids, candidates, questions, listed, context) -> the refusal text of a past-ruling verdict, '' to pass
    key_overlap(reply, earlier)   -> clashing option keys     lint/report_guard.py rule question-keys

THE FORM. A decision on the page (in `context`), or a chat question with 2+ options (in `question`):

    Goal: <the goal, in the owner's terms>
    Problem (<stake>): <the problem in one plain sentence, and why it needs his word>
    Based on (<kind>): <one premise>                                  one to three lines
    Departs from: <what on main> — <what changes>                     after the form; every such line must be valid

<stake> is one of OWNER_STAKES. A Problem line with no stake refuses, on every item.
<kind> is one of PREMISE_KINDS. Each option states its gain and its loss: page `gain` and `lose` fields;
chat `Gain:` and `Lose:` in the option's description. Only a line at a line start counts.

THE OLDER RULES keep their ids and run first, in this order, then the form:
`item-field-rendered` (a field the page draws, and an `n` that is a number: item_n_hit), `stops-named-in-holds` (stops_hit), `item-home-step` (home_step_hit: a new open decision or task's `home` names a roadmap step, or a record where the repo has no roadmap), `port-question`, `uniform-pick`, `press-link`, `command-in-item`,
`gh-login-switch`, `task-names-check`, `task-why-cited` (page items), then the form. `parked-line-id` (park_id_hit) is
separate: it judges a write of meta/page, not an item. A missing Goal, Problem or Based on line, a
Based on count outside 1-3, a kind outside
PREMISE_KINDS and an option with no gain or no loss refuse as `question-form`, and so does a Goal, Problem or
Based on line whose text is only an angle-bracket placeholder (the template copied; `<Button>` inside real
text passes). A Problem line that is
bare, or whose stake is outside OWNER_STAKES, refuses as `owner-judge`. When all of those pass, a missing
or empty `Departs from:` line (a bullet or bold label is read), a line with no separator (" — ", an unspaced
"—", " - " or " -- ") or an empty or placeholder side, and a change side whose first clause (before ";") says
nothing changes (a restatement of main) refuse as `question-departs`: the rule building-port-keeps-behaviour,
in decision port-keeps-behaviour. departs_hit is its one predicate; lint/report_guard.py calls it too.
The page writer's last three rules run after the form: `option-letter-keys` (an option's key is its
position's letter, and a label that opens with a letter tag names that letter), `option-letters-frozen` (an option keeps the
key and id it was shown with, may be reworded but never takes another shown option's label, and each option has a unique id) and `rework-off-page` (an open item never says it is being reworked).
`option-labels-match-chat` runs in hooks/guard.py after all of those, because it reads the session's transcript, which item_hit never sees:
page_label_hit(writes, transcript_path) -> (rule, matched). A chat question cites its item ("Page item: <id>") and writes "a) <text>" per
option; a write of that item whose label for a letter differs from the chat's text for it is refused (chat_page_label_hit).

An update is judged only for the fields it carries. A closed item passes the form: it asks the owner
nothing, and the chat-answer flow writes one. A str_replace on `context` that removes a form line is
refused.
"""
import collections
import datetime
import json
import math
import os
import re
import sys
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.realpath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
# The install's hooks/ folder. lint/ and skills/ sit beside it (decision install-hooks-whole). A stamped copy of
# this file sits in hooks/guard.d/<id>/, where HERE misses both, so guard.py passes its own folder in through
# use_hooks_home. install_path is the one home of the lookup.
HOOKS_HOME = HERE


def use_hooks_home(home):
    """Set the install's hooks/ folder, from which install_path finds lint/ and skills/."""
    global HOOKS_HOME
    HOOKS_HOME = home


def install_path(*parts):
    """A path under the install root, the folder that holds hooks/, lint/ and skills/."""
    return os.path.join(HOOKS_HOME, "..", *parts)


from swlshiv_precompaction import PREMISE_KINDS  # noqa: E402  the one home of the premise kinds
import cut_list  # noqa: E402  the one home of a cut list's total line
from own_session import _CREATED_ID as SESSION_ID, local_session_id  # noqa: E402  the one home of the cloud and local session id shapes
from shared_names import GH_DEFAULT_LOGIN, GH_FALLBACK_LOGIN, SETTINGS_ORG, WIDENING_DEFINITION  # noqa: E402  the one home of the gh logins and the widening definition

PASS = ("", "")
FORM_RULE, STAKE_RULE = "question-form", "owner-judge"
LABELS_RULE = "option-labels-match-chat"

# docs/decisions/owner-judge-test.md, rule `owner-judge`, built against a named incident (incident in
# the record): a decision about CI internals reached the owner, who had no stake in it. The Problem
# line names the stake, one of these.
OWNER_STAKES = ("goal", "money", "risk", "rule", "cannot undo")

# docs/decisions/question-form.md, rule `question-form`, built against a likely risk and a named
# incident (item 92, in the record): a decision reached the owner with no Problem line, no Based on
# line, and a widening option not marked.
_STAKES = "|".join(re.escape(s) for s in OWNER_STAKES)
GOAL_LINE = re.compile(r"^[ \t]*Goal:[ \t]*\S", re.I | re.M)
PROBLEM_LABEL = re.compile(r"^[ \t]*Problem\b", re.I | re.M)
PROBLEM_LINE = re.compile(r"^[ \t]*Problem[ \t]*\((?:%s)\):[ \t]*\S" % _STAKES, re.I | re.M)
# A Based on line starts `Based on (` or `Based on:`; prose that starts "Based on the log" is not one.
BASED_LABEL = re.compile(r"^[ \t]*Based on[ \t]*[(:]", re.I | re.M)
BASED_LINE = re.compile(r"^[ \t]*Based on[ \t]*\(([^()\n]*)\):[ \t]*(\S[^\n]*)", re.I | re.M)
# decision premise-format: a `read` premise names `path:line`. The path holds a "/" or ends in a file extension.
# The lookbehinds stop a match from starting inside a longer token or right after "//", the start of a URL's
# host, so "http://example.com:8080" is no path:line. A "/" before the path is allowed: an absolute path, or
# the path part of a URL ("https://github.com/o/r/blob/main/hooks/guard.py:120").
READ_KIND = "read"
PATH_LINE = re.compile(r"(?<![\w.:@~+-])(?<!//)[\w.@~+-]+(?:/[\w.@~+-]+)*:\d+")
_PATH_SHAPE = re.compile(r"/|\.[A-Za-z]\w*:")


def names_path_line(text) -> bool:
    """Whether `text` holds a path:line token: a path with a "/" or a file extension, then ":" and digits."""
    return any(_PATH_SHAPE.search(m.group(0)) for m in PATH_LINE.finditer(text))
GAIN_TEXT = re.compile(r"\bGain:[ \t]*(?!Lose:)\S", re.I)
LOSE_TEXT = re.compile(r"\bLose:[ \t]*(?!Source:)\S", re.I)
BASED_MAX = 3
# A side or a line's text that is only an angle-bracket placeholder is the template copied verbatim. The one
# home of that check: the Goal, Problem and Based on lines and both sides of a Departs from line call it.
PLACEHOLDER_SIDE = re.compile(r"<[^<>\n]*>")
# The text after the label on each form line, for the placeholder check. Real text that holds angle
# brackets, such as `<Button>`, is no placeholder: only the whole text must be one.
FORM_LINE_TEXT = (("Goal", re.compile(r"^[ \t]*Goal:[ \t]*([^\n]*)", re.I | re.M)),
                  ("Problem", re.compile(r"^[ \t]*Problem(?:[ \t]*\([^()\n]*\))?:[ \t]*([^\n]*)", re.I | re.M)),
                  ("Based on", re.compile(r"^[ \t]*Based on[ \t]*\([^()\n]*\):[ \t]*([^\n]*)", re.I | re.M)))


def is_placeholder(text) -> bool:
    return bool(PLACEHOLDER_SIDE.fullmatch(str(text).strip()))


def placeholder_form_hit(text):
    """(rule, matched) for the first Goal, Problem or Based on line whose text is only a placeholder."""
    for label, rx in FORM_LINE_TEXT:
        if any(is_placeholder(value) for value in rx.findall(text)):
            return FORM_RULE, "%s line that is only a placeholder: write the real text" % label
    return PASS

FORM_REASON = ("A question to the owner states the form, in this order: a line \"Goal: <the goal, in his "
               "terms>\", a line \"Problem (<stake>): <the problem in one plain sentence, and why it needs "
               "his word>\" where stake is one of %s, and one to three lines \"Based on (<kind>): <one "
               "premise>\" where kind is one of %s. A \"Based on (read)\" line names the file and line it read as "
               "path:line, such as docs/plan.md:12; a summary you did not read is kind notes (decision "
               "premise-format). Each option states its gain and its loss. Each loss names its source, after \"Lose:\" "
               "as \"Source: <source>\" in the box and in the option's `source` on the page: a file (path or path:line), a "
               "test (file::test_name), \"(measured <date>, <check and result>)\", or \"unmeasured: checked <what>; "
               "<why that gave no answer>\", such as \"unmeasured: checked the open records for a count; none holds "
               "one\". A gain needs none. Each line above, and each option's "
               "how, gain and lose, is one plain sentence; evidence goes on its own plain lines after the form "
               "lines, which the page shows behind Details."
               % (", ".join(OWNER_STAKES), ", ".join(PREMISE_KINDS)))
PAGE_FORM_REASON = FORM_REASON + (" On the page the lines go in `context`, and each option has a "
                                  "non-empty `gain` and `lose`. An open decision also names the option you "
                                  "recommend in `recommended` (a key of `options`, a list of keys on a multi or "
                                  "ranked item), gives the one-line reason in `why`, and holds in `context` a "
                                  "line that starts `Waiting on:` at column 0, plain text: \"Waiting on: <what "
                                  "is stopped until his answer>; <who acts next>\" (\"nothing stopped\" when "
                                  "nothing is).")
CHAT_FORM_REASON = FORM_REASON + (" In the question box the lines go in the question text, and each "
                                  "option's description holds \"Gain: <text>\" and \"Lose: <text>\". The box has no "
                                  "Details: a line with no form label is refused, so put evidence on the page item "
                                  "and name it on a \"Page item:\" line.")
STAKE_REASON = ("A decision is the owner's only when he can judge it. Write the Problem line as "
                "\"Problem (<stake>): <the problem, and why it needs his word>\", where stake is one of %s. "
                "If no stake fits, do not ask: take your own pick and say it in the reply. "
                "(decision owner-judge-test, a decision reaches the owner only when he can judge it)"
                % ", ".join(OWNER_STAKES))


def _lines_hit(text):
    """(rule, matched) when `text` lacks a form line or holds a malformed one. The first miss, in the
    order of the form."""
    if not GOAL_LINE.search(text):
        return FORM_RULE, "no Goal line"
    state = _problem_state(text)
    if state == "missing":
        return FORM_RULE, "no Problem line"
    if state == "malformed":
        return STAKE_RULE, "Problem line with no stake, or a stake outside the set"
    hit = _based_hit(text)
    if hit[0]:
        return hit
    goal, problem, based = (rx.search(text).start() for rx in (GOAL_LINE, PROBLEM_LABEL, BASED_LABEL))
    if not goal < problem < based:
        return FORM_RULE, "lines out of order: Goal, then Problem, then Based on"
    return placeholder_form_hit(text)


def _problem_state(text):
    """ok, malformed (a Problem line starts a line but is bare or names a stake outside the set), or missing."""
    if PROBLEM_LINE.search(text):
        return "ok"
    return "malformed" if PROBLEM_LABEL.search(text) else "missing"


def _based_hit(text):
    labels = BASED_LABEL.findall(text)
    if not labels:
        return FORM_RULE, "no Based on line"
    if len(labels) > BASED_MAX:
        return FORM_RULE, "%d Based on lines, one to %d allowed" % (len(labels), BASED_MAX)
    found = [(m.group(1).strip().lower(), m.group(2)) for m in BASED_LINE.finditer(text)]
    if len(found) != len(labels) or any(k not in PREMISE_KINDS for k, _ in found):
        return FORM_RULE, "Based on line with no kind, or a kind outside the premise kinds"
    if any(k == READ_KIND and not names_path_line(rest) for k, rest in found):
        return FORM_RULE, "Based on (read) line that names no path:line"
    return PASS


# ------------------------------------------------------------------ each loss names its source
#
# Decision question-form: each option's loss names its source, or says unmeasured plus what was checked and why that
# gave no answer, so the owner can tell a measured cost from a guess. Gains stay unchecked. A page option holds it in
# `source`; a chat description holds `Source: <source>` after its `Lose:`, to the end of that line. The source is a
# citation, so the pointer, sentence and press checks and the word-overlap readers do not read it. The box's
# search-claim check does: a `none` written there is still a claim to the owner.
SOURCE_FROM = "2026-12-24T19:00:00-06:00"  # a set of an item added before this is not judged, so a rebuild of old items passes
LOSE_LABEL = re.compile(r"\bLose:", re.I)
SOURCE_TEXT = re.compile(r"\bSource:[ \t]*([^\n]*)", re.I)
_UNMEASURED = re.compile(r"unmeasured\b", re.I)
_UNMEASURED_CHECKED = re.compile(r"unmeasured:[ \t]*checked[ \t]+([^;]*);(.*)", re.I | re.S)
_FILE_END = re.compile(r"\.[A-Za-z]\w{0,4}$")


def names_loss_source(source) -> bool:
    """Whether `source` says where a loss comes from: a file, with or without a line, a test name, a dated
    `(measured ...)` cite, or `unmeasured: checked <what>; <why>` with both parts filled."""
    text = source.strip() if isinstance(source, str) else ""
    if not text or is_placeholder(text):
        return False
    if _UNMEASURED.match(text):
        found = _UNMEASURED_CHECKED.match(text)
        if not found:
            return False
        what, why = (part.strip(" .") for part in found.groups())
        return (all(part and not is_placeholder(part) for part in (what, why))
                and not re.match(r"nothing\b", what, re.I))
    if "(measured" in text.casefold():
        return _report_guard()._measured(text) == "ok"
    if names_path_line(text):
        return True
    import swlshiv_precompaction
    return any(_FILE_END.search(token) and not token.lower().startswith(("http:", "https:"))
               for token in swlshiv_precompaction.source_tokens(text))


def _split_source(desc):
    """(a chat description without its loss source, the source, "" when it has none). Only a Source after `Lose:` counts."""
    lose = LOSE_LABEL.search(desc)
    found = SOURCE_TEXT.search(desc, lose.end()) if lose else None
    if not found:
        return desc, ""
    return desc[:found.start()] + desc[found.end():], found.group(1)


def _unsourced_options(options):
    """A page item's `options` with no `source`; any other value as it is."""
    if not isinstance(options, list):
        return options
    return [{k: v for k, v in o.items() if k != "source"} if isinstance(o, dict) else o for o in options]


def _unsourced_question(question):
    """A chat question with the loss source cut from each option's description."""
    options = question.get("options")
    if not isinstance(options, list):
        return question
    return dict(question, options=[
        dict(o, description=_split_source(o["description"])[0])
        if isinstance(o, dict) and isinstance(o.get("description"), str) else o for o in options])


# ------------------------------------------------------------------ a question departs from main
#
# docs/decisions/port-keeps-behaviour.md, rule `question-departs`, built against a named incident
# (incident in the record): a lane's "departures" said "Opus above a role's row stays the
# existing ask", which restates decision agent-model-cap. A question to the owner that restates main is not a
# question (rule building-port-keeps-behaviour). Each line at a line start `Departs from: <what on main> —
# <what changes>` must hold both sides, and the change side must not say there is no change. This is the
# one predicate: the chat box, a page decision and the report's Input Needed pick all call it.
DEPARTS_RULE = "question-departs"
# The one pattern for a Departs from line: at a line start, with an optional bullet ("- ", "* ") and an
# optional bold label ("**Departs from:**"). Group 1 is the rest of the line; a CR from CRLF is no part of it.
DEPARTS_LINE = re.compile(r"^[ \t]*(?:[-*+][ \t]+)?(?:\*\*)?Departs from(?:\*\*)?:(?:\*\*)?([^\n]*)", re.I | re.M)
# The separator: an em dash, spaced or not, or " - " or " -- ". The first one splits the line.
DEPARTS_SEPARATOR = re.compile(r"\s*\u2014\s*|\s+--?\s+")
# Whole words and phrases that say the change side restates main. "stay", "remain" and "kept" are not
# here: "Suspense cards stay in Suspense" is a port change that names where a thing goes.
NO_CHANGE = re.compile(r"(?<![\w/-])(?:none|nothing|n/a|no changes?|no difference|unchanged|stays|keeps|as today"
                       r"|as on main|as before|same as|identical to|already)(?![\w/-])", re.I)
# The new-thing change side, "adds <X>": group 1 is X.
PORT_NEW_THING = re.compile(r"adds\b\s*(.*\S)", re.I)
DEPARTS_REASON = ("A question to the owner says how the work departs from main, in a line that starts "
                  "\"Departs from: <what on main> \u2014 <what changes>\", with both sides filled and a change that "
                  "differs from main. If it is new, write \"Departs from: main \u2014 adds <X>\". If the change "
                  "only restates what main does, do not ask: act on main's behaviour.")
PAGE_DEPARTS_REASON = DEPARTS_REASON + " On the waiting page the line goes in `context`."
# The hint that departs_hit adds to the placeholder miss. A Stop refusal (lint/report_guard.py) shows the miss
# without it, since the owner reads that refusal (decision guard-remedy-not-to-owner).
PLACEHOLDER_HINT = ": write the real text"


def departs_sides(rest):
    """(main side, change side, whether a separator split it) of one Departs from line's text. The one parser."""
    parts = DEPARTS_SEPARATOR.split(rest, maxsplit=1)
    if len(parts) < 2:
        return rest.strip(), "", False
    return parts[0].strip(), parts[1].strip(), True


def departs_hit(text) -> str:
    """The miss reason when `text` lacks a valid Departs from line, else "". Every such line must hold a
    non-empty side on each side of the first separator (see DEPARTS_SEPARATOR), neither side only a
    placeholder, and no no-change word in the first clause of the change side: the part before its first
    ";", or the whole side with none. A word after the ";" says what the change does."""
    text = str(text or "")
    lines = DEPARTS_LINE.findall(text)
    if not lines:
        return "no Departs from line"
    for rest in lines:
        main, change, split = departs_sides(rest)
        if not split:
            return "Departs from line with no \u2014, - or -- separator between what is on main and what changes"
        if not main or not change:
            return "Departs from line with an empty side"
        added = PORT_NEW_THING.fullmatch(change)
        if is_placeholder(main) or is_placeholder(change) or (added and is_placeholder(added.group(1))):
            return "Departs from line with a side that is only a placeholder" + PLACEHOLDER_HINT
        word = NO_CHANGE.search(change.split(";", 1)[0])
        if word:
            return "Departs from line whose change side says no change (%r): it restates main" % word.group(0)
    return ""


# ------------------------------------------------------------------ a port question departs or is not asked
#
# docs/decisions/port-keeps-behaviour.md, rule `port-question`, built against a named incident
# (incident in the record): a waiting item about a port or redesign of an
# existing app carries a "Departs from:" line and never holds work, since the existing app answers
# the question. The item is read at the ArtifactData call that writes it.
PORT_WORD = re.compile(r"\b(?:ported|porting|port\s+of|port\s+to|ports\s+the|redesign(?:s|ed|ing)?"
                       r"|rewrite\s+of|rebuild\s+of)\b", re.I)
PORT_REASON = ("A question about a port or redesign of an existing app is asked only when the work "
               "departs from the app, and it never holds work. Add a line to context that starts "
               "\"Departs from: <file>:<symbol> — <what changes>\" (or \"Departs from: main — adds <X>\" "
               "for a new thing), leave out holds, or set port to false if this is not a port.")


# A port's Departs from line names the place on main as "<file>:<symbol>" (backticks around it are read, and
# a path may hold [id], (group) and @ for a Next.js or alias path), or says "main" for a new thing and then
# "adds <X>".
PORT_MAIN_SIDE = re.compile(r"[\w./@\[\]()-]+:(?!//)[\w.$-]+(?:\(\))?")


def port_departs_miss(text) -> str:
    """The miss reason when a port's Departs from line, any of them, is not a valid Departs from line (the
    one predicate, departs_hit: no placeholder or no-change side) or does not name `<file>:<symbol>` on main
    (or `main` with `adds <X>`). "" when each does. A text with no such line is judged elsewhere."""
    text = str(text or "")
    miss = departs_hit(text)
    if miss:
        return miss
    for rest in DEPARTS_LINE.findall(text):
        main, change, _ = departs_sides(rest)
        main = main.strip("`").strip()
        if main.lower() == "main":
            if PORT_NEW_THING.fullmatch(change):
                continue
        elif PORT_MAIN_SIDE.fullmatch(main):
            continue
        return "port item whose Departs from line names no <file>:<symbol> on main"
    return ""


def _item_text(data) -> str:
    return " ".join(str(data.get(k) or "") for k in ("title", "context", "holds"))


def port_item_hit(op: str, data) -> str:
    """The matched text when this write of a waiting item is a port question that skips the rule."""
    if not isinstance(data, dict) or ("kind" in data and data["kind"] not in ("decision", "task")):
        return ""
    if op == "set" and "kind" not in data:
        return ""
    if "port" in data:
        on_port = bool(data["port"])
    else:
        on_port = op == "set" and bool(PORT_WORD.search(_item_text(data)))
    if not on_port:
        return ""
    if data.get("holds"):
        return "port item with holds"
    if (op == "set" or "context" in data) and not DEPARTS_LINE.search(str(data.get("context") or "")):
        return "port item with no Departs from line"
    if op == "set" or "context" in data:
        return port_departs_miss(data.get("context"))
    return ""


def _write_data(entry, cwd=""):
    """The data of one write: `data`, else the JSON in `file_path`, a relative path read against the
    payload's `cwd` (the hook process's own cwd is not the session's). None when neither reads."""
    data = entry.get("data")
    path = entry.get("file_path")
    if data is None and isinstance(path, str) and path:
        try:
            with open(os.path.join(cwd, path) if cwd else path, encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            return None
    return data


# ------------------------------------------------------------------ a pick never widens a shared tool
#
# docs/decisions/uniform-over-variants.md, rule `uniform-pick`, built against a named incident
# (incident in the record): a repo that differs from a shared format changes to match, so an
# option marked `widens: true` is never the item's `recommended` (old name `pick`), a str or any key in a list. In the
# chat box the mark is the words below in an option's label or description, and such an option's label
# never carries (Recommended). Read at the same ArtifactData call.
WIDENS_TEXT = "Goes against your ruling: a repo changes to fit a shared tool, never the tool to fit a repo"
WIDENS_REASON = ("A pick never names an option that widens what a shared tool accepts: the owner ruled that a repo "
                 "changes to fit a shared tool, never the tool to fit a repo. " + WIDENING_DEFINITION + " Make "
                 "`recommended` (or `pick`, its old name, where the item still uses it) an option where the repo "
                 "changes to match the shared format. When every option widens, add an option that does not widen "
                 "and recommend that one.")
CHAT_WIDENS_REASON = ("A recommended option never widens what a shared tool accepts: the owner ruled that a repo "
                      "changes to fit a shared tool, never the tool to fit a repo. " + WIDENING_DEFINITION + " "
                      "Recommend an option where the repo changes to match the shared format, and give the widening "
                      "option no (Recommended) label.")
# Older sessions still write these words in chat; the mark keeps refusing them. No card, rule text or
# reason carries them.
LEGACY_WIDENS_TEXT = "Goes against your uniform ruling (t18)"


def _words_pattern(text):
    # Any run of whitespace between words, so a reflowed or wrapped sentence still matches.
    return r"\s+".join(re.escape(w) for w in text.split())


WIDENS_MARK = re.compile("|".join(_words_pattern(t) for t in (WIDENS_TEXT, LEGACY_WIDENS_TEXT)), re.I)
RECOMMENDED = re.compile(r"\(Recommended\)", re.I)


RECOMMENDED_FIELDS = ("recommended", "pick")  # the item field that holds the recommended option's key, then its old name
WIDENS_KEY = "widens"  # the Python home of the mark's key; call_judge.WIDENING_RULE names it too, and skills/waiting-page/page.html reads the literal in JS


def widens_pick_hit(data) -> str:
    """The matched text when this write's `recommended`, or its old name `pick` (each a str, or a list of keys),
    names an option it marks `widens: true`. An update that carries either without `options` cannot see the stored
    options and passes."""
    if not isinstance(data, dict) or data.get("kind", "decision") != "decision":
        return ""
    options = data.get("options")
    if not isinstance(options, list):
        return ""
    keys = set()
    for field in RECOMMENDED_FIELDS:
        named = data.get(field)
        if isinstance(named, str):
            named = [named]
        if isinstance(named, list):  # an absent or null field names nothing, so it never matches a keyless option
            keys.update(p for p in named if isinstance(p, str))
    if any(isinstance(o, dict) and isinstance(o.get("key"), str) and o["key"] in keys
           and o.get(WIDENS_KEY) is True for o in options):
        return "pick names a widening option"
    return ""


# ------------------------------------------------------------------ the owner acts in place
#
# docs/decisions/act-in-place.md, rules `press-link` and `command-in-item`, built against a named
# incident (incident in the record): an option or step that asks the owner to press in a web app
# carries a link to that exact page, and a step never sends him to a file for a command. Both are
# read at the same ArtifactData call. In the chat box a link is an https:// url in the option's description.
PRESS_LINK_REASON = ("An option or step that asks the owner to press in a web app carries a link to "
                     "that exact page. Put links: [{label, url}] on that option (a task: on the item), "
                     "with the url of the page where he presses; for a pull request or an issue, the "
                     "url of that number.")
CHAT_PRESS_LINK_REASON = ("An option that asks the owner to press in a web app carries a link to that exact "
                          "page. Put an https:// url of the page where he presses in that option's "
                          "description; for a pull request or an issue, the url of that number.")
COMMAND_REASON = ("A step never sends the owner to a file for a command, and never holds one. Put the "
                  "command in the item's `command` field as {powershell, mac}: a PowerShell 5.1-safe "
                  "string (no &&, ||, <<, <<<, /dev/null or export; no pipe to a Unix tool such as head, tail or grep; "
                  "no NAME=value prefix; no `[ ]` test; no backslash at a line end) and a bash or zsh string "
                  "for the Mac, both non-empty. "
                  "Say \"paste the command below\" in the step.")
# A press: press, click, tap in any form; an imperative approve, merge, hit, turn on at the start of
# a clause, `you` allowed before it (a command to the owner, so "the PR merged" and "to merge"
# pass); mark ... ready with a PR or #N as its object, or with "on <ref>" after ready. "press on"
# is not a press, and neither is a press of the waiting page's own buttons or of this item on the
# page: it needs no link. "this item's" link may lead off the page, so it stays a press.
_CLAUSE = r"(?:^\s*|[.;:!?\n]\s*|,\s*|\b(?:and|then|or|please)\s+)(?:you\s+)?"
_PAGE_BUTTON = (r"(?!\s+(?:the\s+)?[\"'“‘]?(?:send|mark\s+done|take\s+my\s+pick)\b"
                r"|\s+this\s+item\b(?!['’]s))")
# An item or step number on the page, "item #47" or "step #2", is not a PR ref.
_REF = r"(?<!\bitem\s)(?<!\bstep\s)(?<!\bitem)(?<!\bstep)#\s*(\d+)"
PRESS_VERB = re.compile(r"\b(?:press(?!\s+on\b(?!\s+(?:the|this|that)\b))(?:es|ed|ing)?"
                        r"|click(?:s|ed|ing)?|tap(?:s|ped|ping)?)\b" + _PAGE_BUTTON +
                        r"|" + _CLAUSE + r"(?:approve|merge|hit|turn\s+(?:it\s+)?on)\b"
                        r"|\bmark(?:s|ed|ing)?\b[^.\n]*?(?:\bprs?\b|pull\s+requests?|" + _REF + r")[^.\n]*?\bready\b"
                        r"|\bmark(?:s|ed|ing)?\b[^.\n]*?\bready\b(?:\s+for\s+review)?\s+(?:on|in|at)\s+"
                        r"(?:the\s+)?(?:[\w./-]*" + _REF + r"|prs?\b|pull\s+requests?|github)",
                        re.I | re.M)
# A web page: GitHub, a PR, a pull request, a ref `home#374`, or Settings as a page name (capital S,
# or "settings page"; never settings.json or claude-settings).
WEB_MARKER = re.compile(r"github|\bpr\b|\bprs\b|pull\s+requests?|" + _REF +
                        r"|(?-i:(?<![\w-])Settings\b(?!\.\w))|\bsettings\s+page\b", re.I)
PRESS_REF = re.compile(_REF, re.I)
_FILE = (r"[\w./-]+\.(?:md|txt|sh|json|py|ps1|ya?ml|toml|html|log|csv)\b"
         r"|\b(?:plans|docs|notes)/[\w./-]+")
COMMAND_FILE = re.compile(_FILE, re.I)
# "the command in/from <file>", and "its command" with a file named, point at a file even with a
# `command` on the item. "run the command" and the like, with a file named, point at a file only when
# the item has no `command`: the step may mean the item's own block. "the command below" never does.
COMMAND_IN_FILE = re.compile(r"\bcommands?\s+(?:in|from|of|inside)\s+(?:the\s+|this\s+)?(?:file\s+)?(?:"
                             + _FILE + ")", re.I)
COMMAND_ITS = re.compile(r"\bits\s+commands?\b", re.I)
_RUN_VERB = r"\b(?:run|runs|copy|paste|execute|use|type)\b"
COMMAND_VERB = re.compile(_RUN_VERB + r"[^.\n]{0,40}\bcommands?\b(?!\s+below)"
                          r"|\bcommands?\s+(?:in|from|of|inside)\b", re.I)
# A task's `command` is {powershell, mac}, each a non-empty string, so the owner's own shell gets a
# block that runs in it. PowerShell 5.1 has none of the bash syntax below: the operators, the
# /dev/null path and an export statement, at a line start or after `;`. A line holding one fails there.
# Four more bash forms are read on the text with strings, comments and here-strings blanked out
# (_ps_bash_form), so PowerShell text that only looks like one passes: a pipe to a Unix-only program
# (PowerShell has `Sort-Object`, `Tee-Object` and `more`, so those are left out; `jq` and `less` are in), a leading `NAME=value`
# before a command (a value that opens `{` + space + letter is a scriptblock, so a hashtable's `E={ Get-Date }` is none; a `}` ends the value, so `b=2}` is none, unless it closes a `${...}` expansion, nested
# one deep as in `${A:-${B}}`; each expansion holds no other `{` or `;`, so a failed read backtracks in linear time), a `[ ... ]` or `[[ ... ]]` test after a statement start or `if`, and a backslash that ends a line
# after a space with a line after it (a `C:\repo\` path ends in no space before its backslash, and a
# lone backslash argument ends the text: `cd \`, and a `cd \` line before a line with no flag is a path).
COMMAND_SHELLS = ("powershell", "mac")
PS_BASH_OPERATOR = re.compile(r"&&|\|\||<<|/dev/null|(?:^|;)\s*export\s", re.M)
PS_BASH_FORMS = re.compile(
    r"\|[ \t]*(?:head|tail|grep|xargs|sed|awk|cut|wc|uniq|tr|tac|jq|less)(?![\w-])"
    r"|(?:^|;)[ \t]*[A-Za-z_][A-Za-z0-9_]*=(?!\{[ \t]+[A-Za-z])(?:\$\{(?:\$\{[^{}\s;]*\}|[^{}\s;])*\}|[^\s;}])*[ \t]+[A-Za-z./]"
    r"|(?:^|[;(]|\b(?:if|elif|while|until)\b)[ \t]*(?:\[[ \t]+[^\]\n]*[ \t]\]|\[\[[ \t]+[^\]\n]*[ \t]\]\])",
    re.M | re.I)
# A backslash that ends a line after a space, with a line after it. When the backslash is the line's only
# argument (`cd \`, the drive root) and the next line does not start with a flag, it is a path, not a continuation.
PS_BASH_CONTINUATION = re.compile(r"^([^\n]*[ \t])\\[ \t]*\r?\n[ \t]*(\S)", re.M)
# A shell line in a step's backtick span or fence, read by guard_core's quote-aware reader. A span
# with a chain (an operator, or two lines) is a shell line when one segment plainly runs a command:
# its command word, after any `VAR=value`, `env`, `time`, `sudo` or `$(` prefix, is in SHELL_PROGRAMS,
# is a hyphenated cmdlet (`get-process`), or is a lowercase word with an argument after it (`grep -n
# x`, `cmd /c git log`). A span with no chain is a shell line when its command is a Verb-Noun cmdlet,
# or a SHELL_PROGRAMS program with an argument, or a lowercase word whose second word is a flag
# (`chmod +x f`). Plain text is no command: `foo|bar` (no space), `title;
# subtitle`, `// a | b` and a markdown table row. A program alone (`git`) names the tool in prose, and
# any other backticked word (`main`) or a file name is not a shell line. A path that starts ./ or ../ is
# a shell line when an argument follows it, when its name has no extension (`./build`), or when it ends
# in a script extension and a run verb comes before the span in its sentence, or the span is a fence.
# `./docs/a.md` and an edited `./hooks/guard.py` are files.
SHELL_PROGRAMS = frozenset(("git", "gh", "cd", "npm", "npx", "node", "python", "python3", "pip", "curl",
                            "brew", "bash", "sh", "zsh", "pwsh", "powershell", "claude", "rm", "mv", "cp",
                            "ls", "cat", "echo", "export", "sudo", "make", "pytest", "docker", "mkdir",
                            "gcloud", "bq", "winget", "gsutil", "kubectl", "terraform", "yarn", "pnpm", "aws",
                            "az", "helm"))
# A span whose command word is any lowercase word and whose second word is a flag (`grep -r x`, `chmod +x
# f`) is a shell line too, as is one whose program is listed. A command word with a path is read by its
# basename, so `/usr/bin/chmod +x f` and `scripts/run.py --x` are shell lines.
SPAN_FLAG = re.compile(r"(?:--?|\+)[A-Za-z]")
SHELL_CMDLET = re.compile(r"[A-Z][a-z]+-[A-Z][A-Za-z]+")
# In a chain a cmdlet may be any case (`get-process`), and a command may be any lowercase word.
CHAIN_CMDLET = re.compile(r"[A-Za-z]+-[A-Za-z]+")
CHAIN_COMMAND = re.compile(r"[a-z][a-z0-9._-]*")
ENV_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
SHELL_SCRIPT_EXT = (".sh", ".ps1", ".py", ".bat", ".cmd")
# A run verb in the step text before a span, back to the last sentence break.
SPAN_RUN_VERB = re.compile(_RUN_VERB + r"(?:(?![.;!?](?:\s|$)).)*$", re.I | re.S)
# An edit verb in the step text before a span, back to the last sentence break: the span is a line the owner
# finds or replaces, so it is quoted text, not a command to run. A run verb in the same sentence wins (see
# command_in_item_hit), and a fence is never quoted. Delete and remove are left out: "Delete the lane with
# `merge --drop 5`" runs the span.
SPAN_EDIT_VERB = re.compile(r"\b(?:find|locate|replace|swap|search\s+for|look\s+for|edit)\b"
                            r"(?:(?![.;!?](?:\s|$)).)*$", re.I | re.S)
# A run verb in the step text after a span, up to the next sentence break: "Find `x --y` and run it" runs it.
SPAN_RUN_AFTER = re.compile(r"(?:(?![.;!?](?:\s|$)).)*?" + _RUN_VERB, re.I | re.S)
EFFECT_TEXT = re.compile(r"\b(?:Gain|Lose):.*?(?=\b(?:Gain|Lose):|$)", re.I | re.S)
CHAT_URL = re.compile(r"https://[^\s)>\]\"']+", re.I)


def _flat_text(value) -> str:
    """One string from a step or option field: a string as is, a dict's string values joined."""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return " ".join(v for v in value.values() if isinstance(v, str))
    return ""


# A clause whose subject is the session ("The session merges it after your pick.", "Claude merges it ...") and that names
# no `you` and no owner who acts ("the owner clicks Approve", "Shivam approves it"): the session makes
# that press, so the owner presses nothing. Only that clause is excused. A press in another clause
# stays ("..., then press Merge", "...: press Merge", "... but click Merge"). An owner's name with no
# act after it ("as the owner asked", "after Shivam's OK"), a past act ("after he approved it") and a
# press of the page's own button ("after he hits Send") ask the owner for nothing.
SESSION_PRESS = re.compile(r"^\s*(?:(?:the|a|this)\s+session|claude)\b", re.I)
# A session clause that asks someone for something ("Claude asks the owner for a click on Merge"), or names a
# press that is not past ("after your click on Merge", "after the owner's press"), hands the press on, so it is
# never excused. "as he asked" and "after he clicked Approve" are past acts and ask for nothing.
SESSION_HANDS_ON = re.compile(r"\b(?:ask|asks|asking|request|requests|requesting|tell|tells|telling|remind|reminds"
                          r"|reminding|click|clicks|clicking|press|presses|pressing|tap|taps|tapping)\b", re.I)
# SESSION_PRESS_OWN is the session's own press verb right after its subject ("The session clicks Merge"): it is
# no hand-on, so it is cut before SESSION_HANDS_ON reads the clause. "after your click" still hands on.
SESSION_PRESS_OWN = re.compile(r"^(\s*(?:(?:the|a|this)\s+session|claude)(?:\s+(?:then|also|\w+ly))*)"
                               r"\s+(?:clicks|presses|taps)\b", re.I)
# "and approves" stays in its clause: "the owner reviews and approves it" is one owner act, not two clauses.
# A bare "and approve" is an order to the owner, so it still starts a clause.
_CLAUSE_BREAK = re.compile(r",|;|:|\(|\s-\s|(?<=[.!?])\s+|\n|\b(?:then|but|so|or)\b"
                           r"|\band\b(?!\s+approv(?:es|ing)\b)", re.I)
# The clauses left after the excused ones are joined with `;`: PRESS_VERB reads it as a clause start, so
# "... but you approve it" stays a press, and mark ... ready reads across it, as across the cut break.
_CLAUSE_JOIN = "; "
OWNER_YOU = re.compile(r"\byou\b", re.I)
OWNER_NAME = re.compile(r"\b(?:the\s+(?:owner|user)|shivam|he|him)\b", re.I)
# The act is the verb the name is subject of: a modal, "to", "just", "please" or an -ly word may come
# between, so "Shivam will approve it" and "the user to just click Merge" act, and "the owner clicked
# Approve" (the button's name, after a past act) does not.
# "the owner's merge" and "the owner's approval" are presses not yet made, as "the owner's click" is, unless the
# approval is already in ("the owner's approval is in"). "merge" is a press only as the last word of its phrase:
# a noun after it ("the owner's merge commit", "merge queue", "merge button") names a thing, not his act.
# "has to", "needs to" and "reviews and" stand before the act as a modal does. A bare "has" does not: "the owner
# has merge rights" names no act, and "the owner has hit Merge" is a past one.
OWNER_ACT = re.compile(r"(?:(?:\s+(?:will|can|must|should|may|then|also|first|now|to|just|please"
                       r"|(?:has|have|needs?)\s+to|\w+ly|\w+s\s+and))*\s+"
                       r"(?:press(?:es|ing)?|click(?:s|ing)?|tap(?:s|ping)?|approv(?:e|es|ing)"
                       r"|merg(?:e|es|ing)|hit(?:s|ting)?|turn(?:s|ing)?\s+(?:it\s+)?on)"
                       r"|['\u2019]s\s+(?:merge(?=\s*(?:[^\w\s]|$)|\s+(?:on|in|at|of|by|for|from|with|before|after"
                       r"|first|and|or|then|so|but|once|when)\b)"
                       r"|approval(?!\s+(?:is|was|has|are|came|comes|arrives?)\b)))\b" + _PAGE_BUTTON, re.I)
_PRESS_LEAD = frozenset(("you", "and", "then", "or", "please"))


def _owner_acts(clause) -> bool:
    """True when an owner's name in `clause` is the subject of a present or future press or act."""
    return any(OWNER_ACT.match(clause, m.end()) for m in OWNER_NAME.finditer(clause))


def _owner_press_text(label, how) -> tuple:
    """(text, press_text) of one option, for _press_field_ok. `text` is the label and the how, one
    text. `press_text` is the label and the how without each clause of the how that the session
    presses (SESSION_PRESS). The label stays a press when it asks for one, unless every press verb in
    it is a verb that such a clause also holds: "Merge it" beside "The session merges it
    after your pick." is the session's act, and "Click Merge on GitHub" is the owner's."""
    text = label + ". " + how
    clauses = [c for c in _CLAUSE_BREAK.split(how) if c and c.strip()]
    session = [c for c in clauses if SESSION_PRESS.search(c) and not OWNER_YOU.search(c)
               and not SESSION_HANDS_ON.search(SESSION_PRESS_OWN.sub(r"\1", c, count=1)) and not _owner_acts(c)]
    if not session:
        return text, text
    # The session's own click ("The session clicks Merge") excuses no "Click" in the label: that asks the owner.
    done = " ".join(SESSION_PRESS_OWN.sub(r"\1", c, count=1) for c in session).lower()
    verbs = [next((w for w in re.findall(r"[a-z]+", m.group().lower()) if w not in _PRESS_LEAD), "")
             for m in PRESS_VERB.finditer(label)]
    label_ok = all(v and re.search(r"\b" + v, done) for v in verbs)
    rest = _CLAUSE_JOIN.join(c for c in clauses if c not in session)
    return text, ("" if label_ok else label + ".\n") + rest


def _press_field_ok(text, links, context="", press_text=None) -> bool:
    """True when this field asks for no web press, or `links` holds a link to the exact page. The
    press verb is read in `press_text`, which is `text` unless the caller leaves out a press the
    session makes (_owner_press_text). The page, and each `#N` that needs a url with /pull/N or
    /issues/N at a number boundary, is read in `text`, or in `context` when `text` names no page."""
    if not PRESS_VERB.search(text if press_text is None else press_text):
        return True
    page = text if WEB_MARKER.search(text) else context
    if not WEB_MARKER.search(page):
        return True
    # A link counts as the page draws it: a string url and a string label (skills/waiting-page/page.html
    # isLink). A link the page does not draw shows the owner nothing to press. `links` that is not a
    # list holds no link.
    urls = [l["url"] for l in (links if isinstance(links, list) else [])
            if isinstance(l, dict) and isinstance(l.get("url"), str) and isinstance(l.get("label"), str)]
    if not urls:
        return False
    return all(any(re.search(r"/(?:pull|issues)/%s(?!\d)" % n, u) for u in urls)
               for n in PRESS_REF.findall(page))


def press_link_hit(op, data) -> str:
    """The matched text when this write names a press in a web app with no link to the exact page.
    The link sits on the option that presses, or on the task. An update of `steps` with no `links`
    cannot see the stored links and passes."""
    if not isinstance(data, dict) or data.get("kind", "decision") not in ("decision", "task"):
        return ""
    options, steps = data.get("options"), data.get("steps")
    if isinstance(options, list):
        for o in options:
            if not isinstance(o, dict):
                continue
            # label and how are one text: the ref may sit in one and the press in the other
            text, press_text = _owner_press_text(_flat_text(o.get("label")), _flat_text(o.get("how")))
            if not _press_field_ok(text, o.get("links"), press_text=press_text):
                return "option presses in a web app with no link to the page"
    if isinstance(steps, list) and (op == "set" or "links" in data):
        # the steps are one text, as command-in-item reads them: the page may sit in one step and
        # the press in another. The title names the page only when the steps name none, and a
        # title alone never makes a press.
        joined = "\n".join(_flat_text(s) for s in steps)
        if not _press_field_ok(joined, data.get("links"), _flat_text(data.get("title"))):
            return "step presses in a web app with no link to the page"
    return ""


def _command_ok(command) -> bool:
    """True when `command` is {powershell, mac} with both a non-empty string."""
    return isinstance(command, dict) and all(isinstance(command.get(k), str) and command[k].strip()
                                             for k in COMMAND_SHELLS)


def _code_spans(text) -> list:
    """Each backtick span and fenced block in `text`, read in one pass, as (start, body, fenced). A
    run of n backticks opens a span that the next run of exactly n closes, as Markdown pairs them; a
    run with no closer is plain text. A fence's first line is its info string and is dropped."""
    spans, i, end = [], 0, len(text)
    while i < end:
        if text[i] != "`":
            i += 1
            continue
        j = i
        while j < end and text[j] == "`":
            j += 1
        run, k, close = j - i, j, -1
        while k < end:
            if text[k] != "`":
                k += 1
                continue
            m = k
            while m < end and text[m] == "`":
                m += 1
            if m - k == run:
                close = k
                break
            k = m
        if close < 0:
            i = j
            continue
        body = text[j:close]
        fenced = run >= 3 and "\n" in body
        if fenced:
            body = body.split("\n", 1)[1]
        spans.append((i, body, fenced))
        i = close + run
    return spans


def _relative_run(words, run) -> bool:
    """True when `words`, whose first word starts ./ or ../, runs that path (see SHELL_PROGRAMS).
    `run` is True when a run verb comes before the span or the span is a fence."""
    name = words[0].rsplit("/", 1)[-1]
    return len(words) >= 2 or "." not in name or (run and name.lower().endswith(SHELL_SCRIPT_EXT))


def _chain_command(word, args) -> bool:
    """True when the command `word`, with `args` words after it, plainly runs a command in a chain."""
    return (word in SHELL_PROGRAMS or bool(CHAIN_CMDLET.fullmatch(word))
            or (args >= 1 and bool(CHAIN_COMMAND.fullmatch(word))))


def _shell_line(span, run, quoted=False) -> bool:
    """True when a segment of this code span runs a shell line (see SHELL_PROGRAMS). `run` is as for
    _relative_run. The segments, their prefixes and their command words come from guard_core, the one
    quote-aware shell reader, so a quote or a comment opener in text hides no command. A line that
    starts with `|` (a table row) or `//` is text and is left out. `quoted` is True when the step finds or
    replaces the span as a line of a file: the span-flag clause (a path or word with a flag) then reads it
    as text, so `scripts/guard-shell.py --hook` quoted for an edit is no command. A listed program, a
    cmdlet and a chain stay shell lines."""
    import guard_core   # loads only for a step that holds a code span
    kept = [line for line in span.splitlines() if not line.strip().startswith(("|", "//"))]
    segments = guard_core.split_segments(guard_core.PosixScript("\n".join(kept)))
    spaced = bool(re.search(r"\s", "\n".join(kept).strip()))   # `foo|bar` is an alternation, not a pipe
    chained = len(segments) >= 2 and spaced
    for segment in segments:
        tokens = guard_core.segment_tokens(segment)
        if tokens is not None:
            found = guard_core.command_indexes(tokens)
            words = list(tokens[found[0]:]) if found else []
        else:   # unparseable text: its first word after any VAR=value is the command
            words = segment.split()
            while words and ENV_ASSIGNMENT.match(words[0]):
                words.pop(0)
        if not words:
            continue
        word = guard_core.basename(words[0])
        if words[0].startswith(("./", "../")):
            if _relative_run(words, run):
                return True
        elif SHELL_CMDLET.fullmatch(words[0]):
            return True
        elif chained and _chain_command(word, len(words) - 1):
            return True
        elif len(words) >= 2 and (word in SHELL_PROGRAMS
                                  or (CHAIN_COMMAND.fullmatch(word) and not quoted
                                      and SPAN_FLAG.match(words[1]))):
            return True
    return False


def _ps_bash_form(text) -> bool:
    """True when PowerShell text holds a bash-only form. PS_BASH_OPERATOR reads the text as it stands;
    PS_BASH_FORMS reads it with each quoted string, here-string and comment blanked to `_` (newlines kept),
    found by guard_core's PowerShell quote walk, the one home of that reading."""
    if PS_BASH_OPERATOR.search(text):
        return True
    import guard_core   # loads only for a task that has a command
    script = guard_core.PowerShellScript(text)
    out = []
    for index, char, quote in guard_core.walk_quotes(script, line_comments=True):
        out.append("_" if quote and char != "\n" else char)
    blanked = "".join(out)
    if PS_BASH_FORMS.search(blanked):
        return True
    for match in PS_BASH_CONTINUATION.finditer(blanked):
        lone = len(match.group(1).split()) == 1
        if not (lone and match.group(2) != "-"):
            return True
    return False


# An unfilled placeholder in a shell command handed to the owner (rule `style-hand-off-runs-as-is`): the command
# must run as it stands. The one home of the check: command_in_item_hit below and lint/report_guard.py
# placeholder_problem (a reply's fenced shell block) both call command_placeholder. Each lookbehind stops a match
# inside a longer word, a `$VAR` or `${VAR}`, or a heredoc `<<`; the angle form takes letters, digits, `-` and `_`
# only, so `< in.txt`, `<<'EOF'`, `2>&1`, `List<int>` and a closing tag `</b>` pass. A heredoc body is data and is
# dropped first (guard_core.strip_heredoc_bodies keeps a body that a shell runs). A comment (`#` to the end of its
# line) is not scanned. An angle word whose name is in KNOWN_MARKUP_TAGS is markup, not a placeholder; any other
# angle word counts, quoted or not (`cd "<repo>"`).
COMMAND_PLACEHOLDER = re.compile(
    r"/dev/sdX\d?(?!\w)"
    r"|(?<![<\w])<[\w-]+>"
    r"|(?<![\w${])YOUR_\w+\b(?!=)"
    r"|(?<![\w$-])your-[\w-]+"
    r"|(?<![\w${])(?:REPLACE_ME|CHANGEME)(?!\w)"
    r"|(?<![\w$.-])(?:xxx|XXX)(?![\w-])")
COMMAND_PLACEHOLDER_HINT = ": fill the real value before it reaches the owner"

# Tag names of the HTML and XML (plist) text that a command greps, seds or echoes.
KNOWN_MARKUP_TAGS = frozenset((
    "br", "title", "div", "html", "body", "head", "p", "b", "i", "a", "span",
    "dict", "key", "string", "array", "plist", "true", "false", "integer", "real", "data", "date"))


def _comment_spans(text):
    """(start, end) of each shell comment of `text`: a `#` outside quotes, at the start or after whitespace, to
    the end of its line. A backslash skips the next character outside single quotes. A quote that never closes
    is a plain character, so one lone apostrophe in prose hides nothing."""
    spans, i, n = [], 0, len(text)
    while i < n:
        char = text[i]
        if char == "\\":
            i += 2
            continue
        if char in "'\"":
            j = i + 1
            while j < n and text[j] != char:
                j += 2 if char == '"' and text[j] == "\\" else 1
            if j < n:
                i = j
        elif char == "#" and (i == 0 or text[i - 1].isspace()):
            end = text.find("\n", i)
            end = n if end < 0 else end
            spans.append((i, end))
            i = end
        i += 1
    return spans


def command_placeholder(text) -> str:
    """The first unfilled placeholder token in a shell command, or ''."""
    if not isinstance(text, str):
        return ""
    if "<<" in text:
        import guard_core   # loads only for a command with a heredoc
        text = guard_core.strip_heredoc_bodies(text)
    comments = _comment_spans(text)
    for found in COMMAND_PLACEHOLDER.finditer(text):
        token = found.group(0)
        if token.startswith("<") and token[1:-1].lower() in KNOWN_MARKUP_TAGS:
            continue
        if any(a <= found.start() < b for a, b in comments):
            continue
        return token
    return ""


def command_in_item_hit(data) -> str:
    """The matched text when a task's `command` is not {powershell, mac}, when its powershell string
    holds bash syntax, when either string holds an unfilled placeholder (command_placeholder), when its steps, joined, send the owner to a file for a command, or when a
    step holds a shell line in backticks. A `command` on the item excuses only the loose verb match
    (COMMAND_VERB); "the command in <file>" and "its command" still point at the file. An update
    with no `command` key leaves the stored one alone."""
    if not isinstance(data, dict) or data.get("kind", "task") != "task":
        return ""
    has_command = _command_ok(data.get("command"))
    if "command" in data and not has_command:
        return "command is not {powershell, mac}"
    if has_command and _ps_bash_form(data["command"]["powershell"]):
        return "powershell command holds a bash operator"
    for shell in ("mac", "powershell") if has_command else ():
        token = command_placeholder(data["command"][shell])
        if token:
            return "%s command holds the placeholder %r%s" % (shell, token, COMMAND_PLACEHOLDER_HINT)
    steps = data.get("steps")
    if not isinstance(steps, list):
        return ""
    texts = [_flat_text(s) for s in steps]
    joined = "\n".join(texts)
    has_file = COMMAND_FILE.search(joined)
    if COMMAND_IN_FILE.search(joined) or (has_file and COMMAND_ITS.search(joined)) \
            or (has_file and not has_command and COMMAND_VERB.search(joined)):
        return "steps send the owner to a file for a command"
    for text in texts:
        for start, body, fenced in _code_spans(text):
            run = fenced or bool(SPAN_RUN_VERB.search(text[:start]))
            after = text[text.index(body, start) + len(body):]
            quoted = (not run and bool(SPAN_EDIT_VERB.search(text[:start]))
                      and not SPAN_RUN_AFTER.match(after))
            if _shell_line(body, run, quoted=quoted):
                return "step holds a shell line"
    return ""


# ------------------------------------------------------------------ a gh command takes its login through GH_TOKEN
#
# docs/decisions/act-in-place.md, rule `gh-login-switch`, built against a named incident (incident in
# the record): a task's `command` runs on the owner's computer as whichever gh login is active there.
# The block takes its login per command through GH_TOKEN from `gh auth token -u <login>`. A
# `gh auth switch` flips one login for every session and terminal on the computer, so it is refused.
GH_LOGINS = (GH_DEFAULT_LOGIN, GH_FALLBACK_LOGIN)
GH_LOGIN_REASON = ("A gh command handed to the owner runs as whichever gh login is active on his computer, and "
                   "`gh auth switch` changes that login for every session and terminal there. Take the login "
                   "through GH_TOKEN, scoped to the block, before the first gh command. If `gh auth token` fails, "
                   "GH_TOKEN stays empty and gh falls back to that machine login, so the block checks the token and stops. "
                   "Bash: the subshell `( export GH_TOKEN=$(gh auth token -u %s); [ -n \"$GH_TOKEN\" ] || exit 1; gh ...; gh ... )`, "
                   "never a bare `export` line. PowerShell 5.1: one wrapped statement `& { $env:GH_TOKEN = (gh auth token -u %s); "
                   "if (-not $env:GH_TOKEN) { throw 'no token' }; try { gh ...; gh ... } finally "
                   "{ Remove-Item Env:GH_TOKEN -ErrorAction SilentlyContinue } }`, never `exit`. "
                   "Each shell takes only its own form. Use `gh auth token -u %s` instead only for a repo %s cannot reach. "
                   "Never print the token: no `echo $GH_TOKEN`, no bare `gh auth token`, no `gh auth status -t`, "
                   "no `set`, `set -x`, `printenv`, `env` or bare `export` beside the token."
                   % (GH_DEFAULT_LOGIN, GH_DEFAULT_LOGIN, GH_FALLBACK_LOGIN, GH_DEFAULT_LOGIN))
GH_NO_TOKEN = "gh command with no GH_TOKEN login before it"
# An empty GH_TOKEN makes gh fall back to the machine login, so the first gh command needs a check that stops first.
GH_NO_CHECK_BASH = "gh command before a check that stops when GH_TOKEN is empty: `[ -n \"$GH_TOKEN\" ] || exit 1`"
GH_NO_CHECK_PS = ("gh command before `if (-not $env:GH_TOKEN) { throw ... }` in the wrapper "
                  "(PowerShell stops on throw, never on exit)")
GH_WORD = re.compile(r"(?<![\w-])gh(?![\w-])")
GH_TOKEN_WORD = re.compile(r"GH_TOKEN", re.I)
GH_AUTH_TOKEN = re.compile(r"(?<![\w-])gh(?:\.exe)?\s+auth\s+token(?![\w-])", re.I)
GH_AUTH_WORDS = re.compile(r"(?<![\w-])gh(?:\.exe)?\s+auth(?![\w-])", re.I)
# The statements that set GH_TOKEN, as one segment's tokens joined by a space: bash `export` (inside a subshell only), PowerShell `$env:`.
_TOKEN_FROM = r"\(gh auth token (?:-u|--user) ([\w-]+)\)"
GH_TOKEN_SET_BASH = re.compile(r"export GH_TOKEN=\$" + _TOKEN_FROM, re.I)
GH_TOKEN_SET_PS = re.compile(r"\$env:GH_TOKEN ?= ?\$?" + _TOKEN_FROM, re.I)
GH_TOKEN_CLEAR = re.compile(r"remove-item (?:-path )?env:GH_TOKEN(?: -(?:erroraction|ea) silentlycontinue)?", re.I)
# The emptiness checks, read as text. The double quotes are required: `[ -n $GH_TOKEN ]` with an empty token is `[ -n ]`, which is true,
# and a single-quoted `'$GH_TOKEN'` is a fixed string, so neither is a check.
_CHECK_TEST = r'(?:\[\[?\s+-n\s+"\$\{?GH_TOKEN\}?"\s+\]\]?|test\s+-n\s+"\$\{?GH_TOKEN\}?")'
# The check and its exit are plain segments of the token's own subshell: in `( ... ( [ -n ... ] || exit 1 ) ... )` the exit
# leaves only the inner subshell, and gh then runs with the token empty.
GH_CHECK_BASH = re.compile(r"\s*" + _CHECK_TEST + r"\s*", re.I)
GH_CHECK_NESTED = re.compile(r"[^(]*\(\s*" + _CHECK_TEST, re.I)
GH_EXIT_BASH = re.compile(r"\s*exit(?:\s+\d+)?\s*")
GH_CHECK_PS = re.compile(r"if\s*\(\s*(?:-not\s+|!\s*)\$env:GH_TOKEN\s*\)", re.I)
GH_PS_TOKEN = re.compile(r"\$env:GH_TOKEN", re.I)
GH_TOKEN_ASSIGN = re.compile(r"(?:export\s+GH_TOKEN|\$env:GH_TOKEN|(?<![\w-])GH_TOKEN)\s*=", re.I)
GH_TOKEN_UNSET = re.compile(r"(?<![\w-])unset\s+GH_TOKEN", re.I)
# gh auth subcommands that print no token. Any other (token, switch, git-credential, an unknown one) is refused.
GH_AUTH_QUIET = ("login", "logout", "refresh", "status", "setup-git")
# The repo prefixes the fallback login cannot reach: the person's own account and the org that now owns the repos.
GH_DEFAULT_REPO_PREFIXES = tuple(owner + "/" for owner in (GH_DEFAULT_LOGIN, SETTINGS_ORG))


def _shell_reading(guard_core, script):
    """[(segment, its tokens or None when the reader cannot parse it, what closed it: `;`, `||`, newline ...)]
    for one script type."""
    ends = []
    segments = guard_core.split_segments(script, ends)
    return [(segment, guard_core.segment_tokens(segment), ends[i] if i < len(ends) else "")
            for i, segment in enumerate(segments)]


def _segment_gh_calls(guard_core, segment, tokens):
    """Each gh command of one segment, as its tokens from the word gh on. A segment the reader cannot
    parse that names gh yields None: a gh command, never a token statement."""
    if tokens is None:
        if GH_WORD.search(segment):
            yield None
        return
    for i in guard_core.command_indexes(tokens):
        if guard_core.basename(tokens[i]) in ("gh", "gh.exe"):
            yield tokens[i:]


def _gh_calls(guard_core, reading):
    """Each gh command of one shell's `reading`, in order (see _segment_gh_calls)."""
    for segment, tokens, _end in reading:
        yield from _segment_gh_calls(guard_core, segment, tokens)


def _subshell_moves(guard_core, segment):
    """(opens, closes) of the bash subshells one segment opens and closes. Only a `(` or `)` outside
    quotes counts, and a `$( ... )` pair counts for neither. A `)` with no `(` before it in the segment
    closes a subshell an earlier segment opened."""
    stack, opens, closes = [], 0, 0
    for index, char, quote in guard_core.walk_quotes(segment):
        if quote:
            continue
        if char == "(":
            command_substitution = index > 0 and segment[index - 1] == "$"
            stack.append(command_substitution)
            opens += not command_substitution
        elif char == ")":
            closes += not stack.pop() if stack else 1
    return opens, closes


def _token_statement(guard_core, tokens):
    """("set", login, powershell), ("clear", "", True) or None for one segment's tokens: the statement that
    sets GH_TOKEN from `gh auth token -u <login>` (bash `export`, PowerShell `$env:`), the PowerShell unset, or neither."""
    at = list(guard_core.command_indexes(tokens or []))
    if not at:
        return None
    rest = list(tokens[at[0]:])
    while rest and rest[-1] == ")":   # the subshell's own close
        rest.pop()
    text = " ".join(rest)
    for form, powershell in ((GH_TOKEN_SET_BASH, False), (GH_TOKEN_SET_PS, True)):
        found = form.fullmatch(text)
        if found:
            return "set", found.group(1), powershell
    if GH_TOKEN_CLEAR.fullmatch(text):
        return "clear", "", True
    return None


def _token_refusal(segment, statement, shell) -> str:
    """The reason a segment that names GH_TOKEN or `gh auth token` is refused. `statement` is its
    _token_statement, or None when it is no accepted statement."""
    shown = " ".join(segment.split())[:80]
    if statement:
        if statement[0] == "clear":
            if shell == "a powershell block":
                return "Remove-Item Env:GH_TOKEN outside the finally of the `& { ... }` wrapper that holds the token"
            return "Remove-Item Env:GH_TOKEN in %s: only PowerShell takes that form" % shell
        if statement[2]:
            if shell == "a powershell block":
                return ("a PowerShell `$env:GH_TOKEN` set outside `& { ... }`, or inside another set: the block is one "
                        "wrapped statement that throws when the token is empty and clears it in finally")
            return "a PowerShell `$env:GH_TOKEN` set in %s: bash takes only the ( export ... ) subshell" % shell
        if shell == "a powershell block":
            return "a bash `export GH_TOKEN` in a powershell block: PowerShell takes only `$env:GH_TOKEN = (...)`"
        return "`export GH_TOKEN` outside a ( ... ) subshell: a bare line leaves the token set in the owner's shell"
    if GH_CHECK_NESTED.match(segment):
        return ("the emptiness check sits in its own ( ... ) subshell: its exit leaves only that subshell, and gh then "
                "runs with the token empty. Put `[ -n \"$GH_TOKEN\" ] || exit 1` directly in the token's subshell: `%s`" % shown)
    if re.search(r"(?<![\w-])remove-item\b", segment, re.I):
        return "Remove-Item Env:GH_TOKEN takes no flag but `-ErrorAction SilentlyContinue`: `%s`" % shown
    if re.match(r"\s*throw\b", segment, re.I):
        return "a throw message that names GH_TOKEN is refused: say `throw 'no token'`: `%s`" % shown
    if GH_TOKEN_UNSET.search(segment):
        return "unset GH_TOKEN is refused: close the bash subshell, or Remove-Item Env:GH_TOKEN in PowerShell"
    if GH_TOKEN_ASSIGN.search(segment):
        return "GH_TOKEN set from something other than `gh auth token -u <login>`: `%s`" % shown
    if GH_AUTH_TOKEN.search(segment):
        return "`gh auth token` outside the GH_TOKEN assignment prints the token: `%s`" % shown
    return "GH_TOKEN named outside the set form (a print or a read of the token is refused): `%s`" % shown


def _prints_environment(guard_core, tokens) -> str:
    """The command in one segment's tokens that dumps the environment or traces commands, or "" (the reader is
    guard_core.prints_environment, shared with rule gh-token-print)."""
    return guard_core.prints_environment(tokens)


def _gh_auth_hit(guard_core, call) -> str:
    """The reason when a `gh auth ...` command, as its tokens from gh on, can print the token or switch the login, else ""."""
    args = list(call[2:])
    sub = next((a for a in args if not a.startswith("-")), "")
    if sub == "switch":
        return "gh auth switch changes the login for every session"
    if sub and sub not in GH_AUTH_QUIET:
        return "gh auth %s can print the token" % sub
    if sub == "status" and guard_core.gh_auth_shows_token(args):
        return "gh auth status with -t prints the token"
    return ""


def _ps_items(guard_core, reading):
    """The PowerShell reading as a flat list: ("seg", text, tokens, end) for the text between braces, then
    ("open",) and ("close",) for each `{` and `}` outside quotes. gh, the token set and the clear sit inside
    `& { ... try { ... } finally { ... } }`, where guard_core's command reader sees no command after `try {`.
    A segment the reader cannot parse stays whole, so it is judged as before."""
    items = []
    for segment, tokens, end in reading:
        cuts = [(i, char) for i, char, quote in guard_core.walk_quotes(segment) if char in "{}" and not quote]
        if tokens is None or not cuts:
            items.append(("seg", segment, tokens, end))
            continue
        start = 0
        for index, char in cuts + [(len(segment), "")]:
            piece = segment[start:index]
            if piece.strip():
                items.append(("seg", piece, guard_core.segment_tokens(guard_core.PowerShellScript(piece)),
                              end if not char else ""))
            if char:
                items.append(("open",) if char == "{" else ("close",))
            start = index + 1
    return items


def _brace_frame(head):
    """The frame a PowerShell `{` opens, by the text before it: the wrapper after `&`, `try`, `finally`, the
    throw check's `if (-not $env:GH_TOKEN)`, or any other block."""
    text = head.strip()
    kind = "other"
    if re.search(r"(?<!&)&$", text):
        kind = "wrap"
    elif re.search(r"(?:^|[\s;])try$", text, re.I):
        kind = "try"
    elif re.search(r"(?:^|[\s;])finally$", text, re.I):
        kind = "finally"
    elif GH_CHECK_PS.fullmatch(text):
        kind = "check"
    return {"kind": kind, "holds": False, "cleared": False, "throws": False}


def _gh_script_hit(guard_core, reading, command, shell="") -> str:
    """The matched text when one shell's `reading` of `command` breaks rule gh-login-switch. `shell` is
    "powershell", "mac" or "" (a str_replace string read as bash). It refuses: a gh command other than a
    quiet `gh auth ...` with no GH_TOKEN login before it, or after the token's bash subshell closed or its
    PowerShell wrapper closed; a gh command before a check that stops when the token is empty (bash
    `[ -n "$GH_TOKEN" ] || exit`, PowerShell `if (-not $env:GH_TOKEN) { throw ... }`), because an empty
    token makes gh run as the machine login; a PowerShell gh command outside the wrapper's `try`; a login
    outside GH_LOGINS; GH_TOKEN set from anything but `gh auth token -u <login>`, or in the other shell's
    form, or in bash outside a `( ... )` subshell, or in PowerShell outside `& { ... }`; any
    `gh auth switch`; any print of the token (`gh auth token`, `gh auth status -t`, an echo, `set -x`,
    `printenv`, `env`); GH_FALLBACK_LOGIN while `command` names a repo of the GH_DEFAULT_LOGIN or the
    SETTINGS_ORG account; a PowerShell wrapper that holds the token and has no `Remove-Item Env:GH_TOKEN`
    in its `finally`. A segment the reader cannot parse counts as a gh command when the word gh is in it,
    and refuses when it names the token, or names `gh auth` beside a set token: the check fails closed there."""
    powershell = shell == "powershell"
    default_repo = next((prefix for prefix in GH_DEFAULT_REPO_PREFIXES if prefix in command.lower()), "")
    uses_token = bool(GH_TOKEN_WORD.search(command))
    login, token_depth, depth = "", 0, 0
    checked, awaiting_exit, head = False, False, ""   # the empty-token check passed; its `||` seen; PowerShell text before a `{`
    stack = []   # PowerShell: the open braces, as _brace_frame frames
    shown = {"mac": "a mac block", "powershell": "a powershell block"}.get(shell, "this text")
    items = _ps_items(guard_core, reading) if powershell else [("seg", s, t, e) for s, t, e in reading]
    for item in items:
        if item[0] == "open":
            stack.append(_brace_frame(head))
            head = ""
            continue
        if item[0] == "close":
            head = ""
            frame = stack.pop() if stack else {"kind": "", "holds": False}
            if frame["kind"] == "check" and frame["throws"] and login and stack and stack[-1]["kind"] == "wrap":
                checked = True
            if frame["kind"] == "wrap" and frame["holds"]:
                if not frame["cleared"]:
                    return "PowerShell GH_TOKEN set with no Remove-Item Env:GH_TOKEN in the finally of its wrapper"
                login, checked = "", False
            continue
        _, segment, tokens, end = item
        if awaiting_exit:   # the segment after `[ -n "$GH_TOKEN" ] ||` stops the subshell only when it is exit
            checked = checked or bool(GH_EXIT_BASH.fullmatch(segment))
            awaiting_exit = False
        if powershell and segment.strip():
            head = segment
        opens = closes = 0
        if not powershell:
            opens, closes = _subshell_moves(guard_core, segment)
        depth += opens
        if GH_TOKEN_WORD.search(segment) or GH_AUTH_TOKEN.search(segment):
            statement = _token_statement(guard_core, tokens)
            if powershell and login and stack and stack[-1]["kind"] == "wrap" and GH_CHECK_PS.fullmatch(segment.strip()):
                pass   # the condition of the throw check, read at its `{`
            elif not powershell and login and end == "||" and GH_CHECK_BASH.fullmatch(segment):
                awaiting_exit = True
            elif statement and statement[0] == "clear":
                if not (powershell and len(stack) > 1 and stack[-1]["kind"] == "finally" and stack[-2]["holds"]):
                    return _token_refusal(segment, statement, shown)
                stack[-2]["cleared"], login = True, ""
            else:
                if not statement or statement[2] != powershell:
                    return _token_refusal(segment, statement, shown)
                if powershell and (login or not stack or stack[-1]["kind"] != "wrap"):
                    return _token_refusal(segment, statement, shown)
                if not powershell and depth < 1:
                    return _token_refusal(segment, statement, shown)
                if statement[1] not in GH_LOGINS:
                    return "gh auth token for %s, a login outside the pair" % statement[1]
                login, checked = statement[1], False
                if powershell:
                    stack[-1]["holds"] = True
                else:
                    token_depth = depth
        else:
            if tokens is None and login and GH_AUTH_WORDS.search(segment):
                return "text the reader cannot parse names gh auth beside a token set: `%s`" % " ".join(segment.split())[:80]
            if uses_token and tokens is not None:
                printed = _prints_environment(guard_core, tokens)
                if printed:
                    return "%s beside a GH_TOKEN set can print the token" % printed
            if powershell and tokens and stack:
                first = list(guard_core.command_indexes(tokens))[:1]
                word = guard_core.basename(tokens[first[0]]) if first else ""
                if word == "exit" and any(frame["holds"] for frame in stack):
                    return "exit in the PowerShell wrapper that holds the token: it closes the owner's terminal; use throw"
                if stack[-1]["kind"] == "check" and word == "throw":
                    stack[-1]["throws"] = True
            for call in _segment_gh_calls(guard_core, segment, tokens):
                if call is not None and list(call[1:2]) == ["auth"]:
                    hit = _gh_auth_hit(guard_core, call)
                    if hit:
                        return hit
                    continue
                if not login:
                    return GH_NO_TOKEN
                if not checked:
                    return GH_NO_CHECK_PS if powershell else GH_NO_CHECK_BASH
                if powershell and not any(frame["kind"] == "try" for frame in stack):
                    return "gh command outside the try of the wrapper: a failure there leaves the token set"
                if login == GH_FALLBACK_LOGIN and default_repo:
                    return "gh command as %s on a %s repo" % (GH_FALLBACK_LOGIN, default_repo)
        depth = max(0, depth - closes)
        if token_depth and depth < token_depth:   # the subshell that held the token is closed
            login, token_depth, checked = "", 0, False
    if any(frame["holds"] for frame in stack):
        return "PowerShell GH_TOKEN set in a wrapper that never closes"
    return ""


def _command_reading(guard_core, shell, text):
    """One shell's reading of `text`. The script type picks the rules, never the tool this call came
    from. A `shell` of "" is a str_replace string: bash's rules read it, or PowerShell's when bash
    cannot read some segment and PowerShell reads every one."""
    if shell == "powershell":
        return _shell_reading(guard_core, guard_core.PowerShellScript(text))
    reading = _shell_reading(guard_core, guard_core.PosixScript(text))
    if not shell and any(tokens is None for _, tokens, _end in reading):
        powershell = _shell_reading(guard_core, guard_core.PowerShellScript(text))
        if all(tokens is not None for _, tokens, _end in powershell):
            return powershell
    return reading


def _gh_counts(text):
    """(gh commands other than `gh auth ...`, mentions of GH_TOKEN) in a command string."""
    if not GH_WORD.search(text):
        return 0, len(GH_TOKEN_WORD.findall(text))
    import guard_core
    commands = 0
    for call in _gh_calls(guard_core, _command_reading(guard_core, "", text)):
        if call is None or list(call[1:2]) != ["auth"]:
            commands += 1
    return commands, len(GH_TOKEN_WORD.findall(text))


def gh_edit_hit(old, new) -> str:
    """The matched text when a str_replace on `command` turns `old` into `new` and leaves a gh command
    that gh_login_hit refuses. The stored command is unseen, so `new` is judged alone, except that the
    one reason GH_NO_TOKEN is excused for an edit that only changes gh commands `old` already held: it
    adds no gh command, and it holds no GH_TOKEN in `old` or `new` for the edit to remove or move, so the
    token the stored command keeps still stands. Every other reason stands. So does an edit that adds
    a repo name of either owner, since the stored login may be GH_FALLBACK_LOGIN."""
    hit = gh_login_hit({"command": new})
    if hit != GH_NO_TOKEN:
        return hit
    old_gh, old_token = _gh_counts(old)
    new_gh, new_token = _gh_counts(new)
    if not old_gh or new_gh > old_gh or old_token or new_token:
        return hit
    for prefix in GH_DEFAULT_REPO_PREFIXES:
        if new.lower().count(prefix) > old.lower().count(prefix):
            return "gh edit that names a %s repo, and the stored login is unseen" % prefix
    return ""


def gh_login_hit(data) -> str:
    """The matched text when a task's `command` fails _gh_script_hit in one shell. Each shell of
    {powershell, mac} is judged on its own and needs its own token: `powershell` by PowerShell's
    rules, where `\\` is a path character, and `mac` by bash's rules. A `command` held as one string
    is a `str_replace` new_str: bash's rules read it, or PowerShell's when bash cannot read some
    segment and PowerShell reads every one."""
    if not isinstance(data, dict) or data.get("kind", "task") != "task":
        return ""
    command = data.get("command")
    if isinstance(command, dict):
        scripts = [(k, command.get(k)) for k in COMMAND_SHELLS]
    else:
        scripts = [("", command)]
    # guard_core holds the one quote-aware shell reader, for bash and PowerShell. It loads only when a
    # command names gh or GH_TOKEN, so the chat-box path loads nothing more.
    for shell, text in scripts:
        if not isinstance(text, str) or not (GH_WORD.search(text) or GH_TOKEN_WORD.search(text)):
            continue
        import guard_core
        # A string that names `$env:GH_TOKEN` is PowerShell's: its wrapper is read as PowerShell, never as bash.
        reader = shell or ("powershell" if GH_PS_TOKEN.search(text) else "")
        hit = _gh_script_hit(guard_core, _command_reading(guard_core, reader, text), text, reader)
        if hit:
            return "%s: %s" % (shell, hit) if shell else hit
    return ""


# ------------------------------------------------------------------ a task names why only the owner can do it
#
# docs/decisions/task-names-its-check.md, rule `task-names-check`, built against a named incident
# (incident in the record): a waiting-page task handed the owner a job a session on his computer then
# did. A task carries a "Why yours:" line naming the check that showed no session could do it.
WHY_YOURS_LINE = re.compile(r"^\s*Why yours:[ \t]*\S", re.I | re.M)
WHY_YOURS_LABEL = re.compile(r"^[ \t]*Why yours\b", re.I | re.M)
TASK_REASON = ("A task is yours to hand over only when no session can do it. If the cloud refused the "
               "act, ask a session on the owner's computer first, by `mail send` or in your report to the "
               "session that started you. Then add a line to context that starts \"Why yours: "
               "<the check that showed no session could do it>\".")


WHY_RULE = "task-why-cited"
WHY_CITED_REASON = ("A Why yours line that says a session cannot do the act must cite what shows it. End the line with "
                    "\"(route <id>)\", an id from the route rows file whose row on this surface says refused or asks, or "
                    "with \"(measured <YYYY-MM-DD>, <the check and its result>)\". A row that says the act works, an "
                    "id no row holds, and a measurement with no date do not count. The page reads no refusals file, so "
                    "a tool name in backticks is no cite. (decision claims-carry-backing, part (v), rule task-why-cited)")
# lint/report_guard.py why_yours_verdict kinds that refuse on the page, with the cause the refusal's `matched` carries.
# "unknown" (a file or row that did not read) and "unread" never refuse: a read that could not run is not a finding.
WHY_CAUSES = {"none": "no cite", "undated": "undated measured", "works": "works row", "dead": "unknown id"}


def _report_guard():
    """lint/report_guard.py, loaded here and not at import, as hooks/reply_judge.py loads it."""
    lint = os.path.join(HERE, "..", "lint")
    if lint not in sys.path:
        sys.path.append(lint)
    import report_guard
    return report_guard


def why_cited_hit(text: str, fragments: bool = False) -> str:
    """The cause when a Why yours line of `text` gives a capability reason its cite does not back, else "". The page
    accepts a route cite and a dated measured cite, and reads no refusals file. A line with no route cite never reads
    the rows file. With `fragments`, each other line of `text` has its cite tokens judged on their own: a str_replace
    that swaps only a cite carries no Why yours line, and `new_str` must still hold a cite that backs."""
    lines = text.splitlines()
    labelled = [line for line in lines if WHY_YOURS_LINE.match(line)]
    # A plain substring gate, so report_guard (which holds the cite regexes) loads only for a line that may hold a cite.
    # A Based on line is the form's own premise line: "Based on (measured): ..." names a kind, not a dated cite.
    loose = [line for line in lines if fragments and not WHY_YOURS_LINE.match(line) and not BASED_LABEL.match(line)
             and ("(route" in line.casefold() or "(measured" in line.casefold())]
    if not (labelled or loose):
        return ""
    guard = _report_guard()
    for line in labelled:
        cause = WHY_CAUSES.get(guard.why_yours_verdict(None, line.strip())[0])
        if cause:
            return cause
    for line in loose:
        cause = WHY_CAUSES.get(guard.cite_tokens_verdict(line.strip())[0])
        if cause:
            return cause
    return ""


def task_check_hit(op: str, data):
    """(rule, matched) when this write of a waiting-page task has no Why yours line, or a line whose capability reason
    its cite does not back. An update that carries no `context` cannot change the line and passes, as does one with
    no `kind`."""
    if not isinstance(data, dict) or data.get("kind") != "task":
        return PASS
    if not (op == "set" or "context" in data):
        return PASS
    context = str(data.get("context") or "")
    if not WHY_YOURS_LINE.search(context):
        return "task-names-check", "task with no Why yours line"
    cause = why_cited_hit(context)
    return (WHY_RULE, cause) if cause else PASS


def task_str_replace_hit(entry):
    """(rule, matched) when a str_replace on `context` removes the Why yours line or its label, or adds one whose
    capability reason its cite does not back. It carries no `data`, so it is read from old_str and new_str; the
    guard cannot see the stored kind, so it judges a context edit that touches the line, whatever the item's kind.
    An edit that removes only the reason after the label passes: the stored line is unseen, so old_str is no
    different from any prose."""
    if entry.get("field") != "context":
        return PASS
    old, new = str(entry.get("old_str") or ""), str(entry.get("new_str") or "")
    if WHY_YOURS_LINE.search(old) and not WHY_YOURS_LINE.search(new):
        return "task-names-check", "context edit that removes the Why yours line"
    if len(WHY_YOURS_LABEL.findall(old)) > len(WHY_YOURS_LABEL.findall(new)):
        return "task-names-check", "context edit that removes the Why yours label"
    cause = why_cited_hit(new, fragments=True)
    return (WHY_RULE, cause) if cause else PASS


# ------------------------------------------------------------------ each form line is one plain sentence
#
# Owner pick on waiting-page item 1122, option c (20:55 CST Dec 11, 2026; decision question-form): each form line and each
# option's how, gain and lose is one plain sentence, and evidence goes on its own plain lines, which the page folds behind
# Details. "One" is the owner's own count; no word or character limit exists. A `set` of an item added before the
# cutoff is not judged, so `export_page.py --rebuild` of old items passes.
SENTENCE_FROM = "2026-12-11T20:55:00-06:00"
# The labelled lines: the sentence check judges each, and a chat question line carries one of these labels. Meanwhile and
# Page item lines are never required, only held to one sentence.
_LABEL = (r"^[ \t]*(?:[-*+][ \t]+)?(?:\*\*)?(Goal|Problem|Based on|Departs from|Waiting on|Meanwhile|Page item)"
          r"(?:\*\*)?[ \t]*(?:\([^()\n]*\))?(?:\*\*)?[ \t]*:")
LABELLED_LINE = re.compile(_LABEL, re.I)
JUDGED_LINE = re.compile(_LABEL + r"(?:\*\*)?[ \t]*(\S[^\n]*)", re.I | re.M)
# Text a sentence break must not be read in. Only a "." "!" or "?" followed by white space splits (SENTENCE_SPLIT), so a
# path, a URL or a dotted number, which hold no white space, never split and need no mask.
_QUOTED = re.compile(r'"[^"\n]*"|“[^”\n]*”|‘[^’\n]*’')
_ELLIPSIS = re.compile(r"\.{2,}")
# etc., Inc., Co. and U.S. can end a sentence, so each hides a break only before a lower-case word, a digit or "(,;". The
# (?-i:) keeps that test case-sensitive inside the case-blind pattern.
_ABBREVIATION = re.compile(r"\b(?:e\.g|i\.e|vs|cf|a\.m|p\.m|Mr|Mrs|Ms|Dr|St|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)\.|"
                           r"\b(?:etc|Inc|Co|U\.S)\.(?=\s+(?-i:[a-z0-9(,;]))|\b(?:No|v)\.(?=\s*\d)", re.I)


def _masked(text) -> str:
    """`text` with the spans a sentence break must not be read in turned to same-length filler: code spans, paired
    quotes, ellipses, abbreviations, and the widening mark sentence (dropped with its full stop)."""
    text = re.sub(r"\s*(?:%s)[.!?]*" % WIDENS_MARK.pattern, "", text, flags=re.I)
    for start, body, fenced in reversed(_code_spans(text)):
        run = len(re.match(r"`+", text[start:]).group(0))
        end = (text.find("\n", start + run) + 1 if fenced else start + run) + len(body) + run
        text = text[:start] + "_" * (end - start) + text[end:]
    for rx in (_QUOTED, _ELLIPSIS, _ABBREVIATION):
        text = rx.sub(lambda m: m.group(0).replace(".", "_"), text)
    return text


def _sentences(text) -> int:
    """The number of sentences in `text`: the parts SENTENCE_SPLIT gives over the text with its masked spans."""
    return len([p for p in SENTENCE_SPLIT.split(_masked(str(text)).strip()) if p.strip()])


def one_sentence(text) -> bool:
    return _sentences(text) <= 1


def _sentence_miss(what, text) -> str:
    return "" if one_sentence(text) else "%s has more than one sentence: cut it to one plain sentence" % what


def _line_sentence_miss(context, skip=()) -> str:
    """The miss for the first labelled form line of `context` that holds more than one sentence, else "". A line in
    `skip` is unchanged text an edit carries over, and is not judged."""
    for m in JUDGED_LINE.finditer(context):
        if m.group(0).strip() in skip:
            continue
        miss = _sentence_miss("%s line" % m.group(1).split("(")[0].strip(), m.group(2))
        if miss:
            return miss
    return ""


def _effects_sentence_miss(parts) -> str:
    """The miss for the first (what, text) of `parts` that holds more than one sentence, else "". Callers pass each
    option's how, gain and lose, named by option."""
    for what, text in parts:
        if isinstance(text, str):
            miss = _sentence_miss(what, text)
            if miss:
                return miss
    return ""


def _told_by_another_check(line) -> bool:
    """A box line with no form label that another check tells the box to carry: the past-ruling check's `Unvetted:` line,
    and a `Sheet check:` line, which the search-claim check reads. Each is read by its reader's own pattern."""
    if UNVETTED_LINE.match(line):
        return True
    search_claims = _claims()
    return bool(search_claims and search_claims.SHEET_LINE_RE.match(line))


# ------------------------------------------------------------------ one record for an ask, and the form checks on it
#
# A question box, a waiting-page decision write and a reply's Input Needed item each become a QuestionRecord (box_records, page_record,
# reply_records), and the form checks read that record. Each surface runs its own checks in its own order (BOX_CHECKS,
# PAGE_CHECKS, REPLY_CHECKS). A str_replace is no QuestionRecord: it keeps its old and new text (form_str_replace_hit).

# `n` is the option's position from 1: a box counts only its dict options, a page counts every entry. `parts` is
# [(how|gain|lose, text)] for the sentence check, a list so that a second `Gain:` of one description is judged too.
# `description` is a box option's whole description, "" on the page. `source` is the loss source, as written.
Option = collections.namedtuple("Option", "n label description parts has_gain has_lose source")
# `text` holds the form lines (box question, page context, reply question), `options` is [Option] and `why` the page's
# reason: each is None when this write does not carry it. `added` is a page item's date. `raw` is the surface's own
# dict (the box question, the page data), for the checks that read every string of it.
QuestionRecord = collections.namedtuple("QuestionRecord", "surface op text options why added raw")


def _box_option(n, option) -> Option:
    description = _option_text(option, "description")
    cut, source = _split_source(description)
    prose = CHAT_URL.sub("", cut)  # a url in the description is a link label (see _box_press_hit), not prose
    effects = list(EFFECT_TEXT.finditer(prose))
    parts = [("how", prose[:effects[0].start()] if effects else prose)]
    parts.extend((e.group(0)[:4].lower(), e.group(0).split(":", 1)[1]) for e in effects)
    return Option(n, _option_text(option, "label"), description, parts, bool(GAIN_TEXT.search(description)),
                  bool(LOSE_TEXT.search(description)), source)


def box_records(tool_input):
    """The QuestionRecord of each question of an AskUserQuestion input with two or more options, in order. A question with fewer
    asks the owner no choice."""
    questions = tool_input.get("questions") if isinstance(tool_input, dict) else None
    for question in questions if isinstance(questions, list) else []:
        options = question.get("options") if isinstance(question, dict) else None
        options = [o for o in options if isinstance(o, dict)] if isinstance(options, list) else []
        if len(options) >= 2:
            yield QuestionRecord("box", "box", str(question.get("question") or ""),
                      [_box_option(n, o) for n, o in enumerate(options, 1)], None, None, question)


def _page_options(options):
    """[Option] of a page item's `options`, else None when it is no list."""
    if not isinstance(options, list):
        return None
    return [Option(n, _option_text(o, "label"), "", [(key, o.get(key)) for key in ("how", "gain", "lose")],
                   _filled(o.get("gain")), _filled(o.get("lose")), o.get("source"))
            for n, o in enumerate(options, 1) if isinstance(o, dict)]


def page_record(op, data) -> QuestionRecord:
    """The QuestionRecord of a waiting-page set or update. An update that carries no `context` has no text to judge."""
    why = data.get("why")
    return QuestionRecord("page", op, str(data.get("context") or "") if op == "set" or "context" in data else None,
               _page_options(data.get("options")), why if isinstance(why, str) else None, data.get("added"), data)


def reply_records(section) -> list:
    """One QuestionRecord for each question of a reply's Input Needed item (reply_questions). The form reads its text alone."""
    return [QuestionRecord("reply", "reply", text, None, None, None, None) for text in reply_questions(section)]


def _old_item(ask, cutoff) -> bool:
    """A page `set` of an item added before `cutoff`, which that rule does not judge."""
    return ask.op == "set" and ask.added not in (None, "") and not _added_after_cutoff(ask.added, cutoff)


def _form_miss(miss, rule=FORM_RULE):
    return (rule, miss) if miss else PASS


def _lines_check(ask):
    return PASS if ask.text is None else _lines_hit(ask.text)


def _effects_check(ask):
    """The first option with no gain or no loss."""
    for o in ask.options or ():
        name = "'%s'" % (o.label or o.n) if ask.surface == "box" else "%d" % o.n
        if not o.has_gain:
            return FORM_RULE, "option %s has no gain" % name
        if not o.has_lose:
            return FORM_RULE, "option %s has no lose" % name
    return PASS


def _source_check(ask):
    """The first option whose loss names no source (names_loss_source). A `set` added before SOURCE_FROM is not
    judged; an update that carries `options` is."""
    if _old_item(ask, SOURCE_FROM):
        return PASS
    for o in ask.options or ():
        if not names_loss_source(o.source):
            if ask.surface == "box":
                return FORM_RULE, "option '%s' names no source for its loss: add `Source:` after `Lose:`" % (
                    o.label or o.n)
            return FORM_RULE, "option %d names no source for its loss in `source`" % o.n
    return PASS


def _departs_check(ask):
    return PASS if ask.text is None else _form_miss(departs_hit(ask.text), DEPARTS_RULE)


def _waiting_check(ask):
    if ask.text is None or waiting_filled(ask.text):
        return PASS
    return FORM_RULE, "no Waiting on line, or one with no text after the colon"


def _sentence_check(ask):
    """The first form line, option how, gain or lose, or `why` of more than one sentence. The box has no Details, so a
    non-blank box line with no form label is a miss too, unless another check tells the box to carry it
    (_told_by_another_check). A page `set` added before SENTENCE_FROM is not judged."""
    if _old_item(ask, SENTENCE_FROM):
        return PASS
    miss = "" if ask.text is None else _line_sentence_miss(ask.text)
    miss = miss or _effects_sentence_miss([("option %d's %s" % (o.n, name), text)
                                           for o in ask.options or () for name, text in o.parts])
    if not miss and ask.why is not None:
        miss = _sentence_miss("why", ask.why)
    if not miss and ask.surface == "box":
        for line in ask.text.split("\n"):
            if line.strip() and not LABELLED_LINE.match(line) and not _told_by_another_check(line):
                miss = "a line with no form label (the box has no Details): %s" % line.strip()[:60]
                break
    return _form_miss(miss)


def _box_widens_hit(ask):
    for o in ask.options:
        if RECOMMENDED.search(o.label) and WIDENS_MARK.search(o.label + " " + o.description):
            return "uniform-pick", "recommended option goes against the uniform ruling"
    return PASS


def _box_press_hit(ask):
    for o in ask.options:
        desc = _split_source(o.description)[0]
        # a url in the description shows as its own text, so it is its own label
        links = [{"label": u, "url": u} for u in CHAT_URL.findall(desc)]
        # the page scans label and how; Gain and Lose text says what the pick does to the owner, not what he presses
        text, press_text = _owner_press_text(o.label, EFFECT_TEXT.sub("", desc))
        if not _press_field_ok(text, links, press_text=press_text):
            return "press-link", "option presses in a web app with no url to the page"
    return PASS


def _box_pointer_check(ask):
    return _form_miss(pointer_miss(_all_strings(_unsourced_question(ask.raw))))


def _box_recommendation_check(ask):
    return _form_miss(chat_recommendation_miss(ask))


def _page_recommendation_check(ask):
    return _form_miss(recommendation_miss(ask.op, ask.raw))


# Each surface's checks, first miss wins. The box runs its two older rules first; the page's older rules and its
# pointer check run in item_hit, around these. A reply is held to the Goal, Problem and Based on lines only.
BOX_CHECKS = (_box_widens_hit, _box_press_hit, _lines_check, _effects_check, _departs_check, _source_check,
              _sentence_check, _box_pointer_check, _box_recommendation_check)
PAGE_CHECKS = (_lines_check, _effects_check, _source_check, _departs_check, _page_recommendation_check,
               _waiting_check, _sentence_check)
REPLY_CHECKS = (_lines_check,)


def _first_hit(ask, checks):
    for check in checks:
        hit = check(ask)
        if hit[0]:
            return hit
    return PASS


# ------------------------------------------------------------------ a page decision states the form


def decision_form_hit(op: str, data):
    """(rule, matched) when this write of a waiting-page decision breaks the form. A closed item and a
    record that is not a decision pass. An update is judged for the fields it carries, and only with kind
    decision: the guard cannot see the stored kind. A kindless update that skips the form still holds its `why`
    and each option's how, gain and lose to one sentence."""
    if not isinstance(data, dict) or data.get("status") == "closed":
        return PASS
    ask = page_record(op, data)
    if op == "set":
        if data.get("kind") not in (None, "decision"):
            return PASS
    elif data.get("kind") is None:
        # The guard cannot see the stored kind. A Why yours line is the task marker, so a context that holds one is
        # a task's and passes, even when a Goal line opens it. Otherwise an update with no kind is a decision when
        # its context carries the decision form's Goal line; a context with no Goal line is a task's, and passes.
        context = str(data.get("context") or "")
        if WHY_YOURS_LINE.search(context) or not GOAL_LINE.search(context):
            # The one-sentence rule reads `why` and the options on every update that carries them, the form or not
            return _first_hit(ask._replace(text=None), (_source_check, _sentence_check))
    elif data.get("kind") != "decision":
        return PASS
    return _first_hit(ask, PAGE_CHECKS)


def _filled(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


# The Waiting on line: plain text at column 0, case-sensitive, with text after the colon. It mirrors the page's
# split in skills/waiting-page/page.html (`/^Waiting on:\s*\S/`, tested on each line, the function that reads the
# context): the two patterns must stay the same, so a line the rule accepts is a line the page draws. It is
# matched per line, as the page does, so `\s*` never reaches the next line. The rule does not check line order.
WAITING_LINE = re.compile(r"^Waiting on:\s*\S")


def waiting_filled(text) -> bool:
    """True when `text` holds a Waiting on line the page draws."""
    return any(WAITING_LINE.match(line) for line in str(text or "").split("\n"))


def _key_shape_miss(value, keys, multi):
    """Why `value` is no recommendation of this kind of item, else "". `keys` is the option keys, or None when
    the write carries no options (an update): then only the shape is judged. `multi` is True, False, or None
    when the write does not say (an update that carries neither flag): then either shape is accepted."""
    if isinstance(value, list):
        if multi is False:
            return "recommended is a list, but this item picks one option"
        if (not value or any(not isinstance(k, str) or not k.strip() for k in value)
                or len(set(value)) != len(value)):
            return "recommended is an empty list, or one that repeats a key"
        if keys is not None and any(k not in keys for k in value):
            return "recommended names an option the item does not have"
        return ""
    if multi is True:
        return "recommended is one key, but this item takes a list"
    if not _filled(value):
        return "no recommendation: recommended is blank"
    if keys is not None and value not in keys:
        return "recommended names an option the item does not have"
    return ""


def recommendation_miss(op: str, data) -> str:
    """The miss when this decision write shows no visible recommendation, else "". A set must carry a valid
    recommendation (`recommended`, else its old name `pick`, as the page's recOf reads them) and a non-blank
    `why`. An update is judged only for the fields it carries: the guard cannot see the stored item."""
    full = op == "set"
    # A null `recommended` or `pick` is absent: it names no option. A write that carries only nulls is refused.
    carried = [f for f in RECOMMENDED_FIELDS if data.get(f) is not None]
    touched = any(f in data for f in RECOMMENDED_FIELDS)
    options = data.get("options")
    keys = ({o.get("key") for o in options if isinstance(o, dict) and isinstance(o.get("key"), str)}
            if isinstance(options, list) else None)
    if full or touched:
        if not carried:
            return "no recommendation: name the recommended option's key in `recommended`"
        if full and keys is None:
            return "no recommendation: the item has no options to recommend"
        flags = [data.get(f) for f in ("multi", "ranked") if f in data]
        multi = (any(v is True for v in flags)) if (full or flags) else None
        miss = _key_shape_miss(data.get(carried[0]), keys, multi)
        if miss:
            return miss
    if (full or "why" in data) and not _filled(data.get("why")):
        return "no why: write the one-line reason for the recommendation in `why`"
    return ""


def form_str_replace_hit(entry):
    """(rule, matched) when a str_replace on `context` removes a Goal, Problem or Based on line, or swaps
    the Problem line for one that names no stake from the set. It carries no `data`, so it is read from old_str and new_str."""
    if entry.get("field") != "context":
        return PASS
    old, new = str(entry.get("old_str") or ""), str(entry.get("new_str") or "")
    if GOAL_LINE.search(old) and not GOAL_LINE.search(new):
        return FORM_RULE, "context edit that removes the Goal line"
    # Any Problem line in old_str, a stake line or a bare one stored before the stake rule held, may only
    # become a labelled stake line. A page item carries no stood pick, so no edit keeps a bare line.
    if PROBLEM_LABEL.search(old) and not PROBLEM_LINE.search(new):
        if PROBLEM_LABEL.search(new):
            return STAKE_RULE, "context edit that leaves a Problem line with no stake, or one outside the set"
        return FORM_RULE, "context edit that removes the Problem line"
    if BASED_LABEL.search(old) and not BASED_LABEL.search(new):
        return FORM_RULE, "context edit that removes the Based on line"
    # The new text is judged by the one Based on check when it holds a Based on line, so a swap cannot
    # leave a read premise with no path:line.
    if BASED_LABEL.search(new):
        hit = _based_hit(new)
        if hit[0]:
            return hit
    hit = placeholder_form_hit(new)
    if hit[0]:
        return hit
    # A context edit that holds a Departs from line in old_str or new_str keeps a valid one: dropping it, or
    # writing one that restates main, is refused. An edit with no such line in either is not judged.
    if DEPARTS_LINE.search(old) or DEPARTS_LINE.search(new):
        miss = departs_hit(new)
        if miss:
            return DEPARTS_RULE, "context edit that leaves no valid Departs from line (%s)" % miss
    # The same for the Waiting on line: an edit may swap it for another with text, never drop or blank it.
    if waiting_filled(old) and not waiting_filled(new):
        return FORM_RULE, "context edit that removes the Waiting on line, or leaves it with no text"
    miss = _line_sentence_miss(new, skip=tuple(line.strip() for line in old.split("\n")))
    if miss:
        return FORM_RULE, "context edit that leaves a line: " + miss
    return PASS


def item_hit(op, entry, cwd="", session_id=None):
    """(rule, matched) for one write of a waiting item that a rule refuses, else ("", ""). `session_id` is the
    writer's, for the cross-repo check."""
    data = _write_data(entry, cwd)
    hit = item_field_hit(op, entry, data)
    if hit:
        return "item-field-rendered", hit
    hit = item_n_hit(op, entry, data)
    if hit:
        return "item-field-rendered", hit
    if op == "str_replace":
        if entry.get("field") in CROSS_REPO_FIELDS:
            return CROSS_REPO_RULE, CROSS_REPO_EDIT_REASON
        hit = placed_edit_hit(entry)
        if hit:
            return PLACED_RULE, hit
        hit = task_str_replace_hit(entry)
        if hit[0]:
            return hit
        if entry.get("field") == "command":
            # The stored command is unseen: gh_edit_hit judges new_str, less an edit that only changes
            # a gh command old_str held.
            hit = gh_edit_hit(str(entry.get("old_str") or ""), entry.get("new_str"))
            if hit:
                return "gh-login-switch", hit
        hit = form_str_replace_hit(entry)
        if hit[0]:
            return hit
        if _judged_fragment(entry.get("field")):
            hit = pointer_miss([entry.get("new_str") or ""])
            if hit:
                return FORM_RULE, hit
        # The stored item is unseen, so the two text rules judge the text this edit adds, in any field.
        new = [str(entry.get("new_str") or "")]
        hit = key_named_hit(new)
        if hit:
            return "option-letter-keys", hit
        hit = reworked_hit(new)
        if hit:
            return "rework-off-page", hit
        return PASS
    hit = stops_hit(op, data)
    if hit:
        return STOPS_RULE, hit
    hit = placed_hit(op, entry, data)
    if hit:
        return PLACED_RULE, hit
    hit = home_step_hit(op, data, cwd)
    if hit:
        return HOME_RULE, hit
    hit = port_item_hit(op, data)
    if hit:
        return "port-question", hit
    page_repo = _page_repo(cwd)
    hit = cross_repo_hit(op, data, page_repo, session_id) if page_repo else None
    if hit:
        return CROSS_REPO_RULE, hit
    hit = widens_pick_hit(data)
    if hit:
        return "uniform-pick", hit
    hit = press_link_hit(op, data)
    if hit:
        return "press-link", hit
    hit = command_in_item_hit(data)
    if hit:
        return "command-in-item", hit
    hit = gh_login_hit(data)
    if hit:
        return "gh-login-switch", hit
    hit = task_check_hit(op, data)
    if hit[0]:
        return hit
    hit = decision_form_hit(op, data)
    if hit[0]:
        return hit
    hit = page_pointer_hit(op, data)
    if hit:
        return FORM_RULE, hit
    hit = option_letter_hit(op, data)
    if hit:
        return "option-letter-keys", hit
    hit = frozen_letters_hit(op, data)
    if hit:
        return FROZEN_RULE, hit
    hit = rework_off_page_hit(data)
    if hit:
        return "rework-off-page", hit
    return PASS


# ------------------------------------------------------------------ the writes of a waiting page, one filter
#
# The one home of "which ArtifactData writes are waiting-page item writes". hooks/guard.py (the form
# check) and hooks/call_judge.py (the model review) both read it, so the two never disagree on a write.
WAITING_ITEMS = "items"
WAITING_ASKS = "asks"  # the owner's own questions, each answered by a session in its `reply`
ITEM_OPS = ("set", "update", "str_replace")
# The ops rule `page-writer-only` refuses a non-holder: every item write, and a delete. No form rule reads a delete, so ITEM_OPS stays without it.
WRITER_OPS = ITEM_OPS + ("delete",)


def _git_root_of(cwd):
    here = os.path.realpath(cwd or os.getcwd())
    while True:
        if os.path.exists(os.path.join(here, ".git")):
            return here
        parent = os.path.dirname(here)
        if parent == here:
            return None
        here = parent


def _layout():
    """lint/layout.py, the one home of the layout and the mockup home."""
    lint = install_path("lint")
    if lint not in sys.path:
        sys.path.append(lint)
    import layout
    return layout


def waiting_page_root(tool_input, cwd, any_form=False):  # glossary-ok: the name main already uses
    """The git root of cwd's repo when the call's url is that repo's waiting page (lint/layout.py, the one
    home), else None. A repo with no page reads as unknown; only the none-key check judges its calls.
    `any_form` is layout.is_waiting_page_url's: the page's id in any url form. A claude-artifacts db call carries its `slug`
    beside the url made from it: a slug that names no artifact the repo registers counts as the repo's page when it has one
    (ruling mac-db-unknown-artifact-id, owner, Nov 10)."""
    layout = _layout()
    root = _git_root_of(cwd)
    if not root:
        return None
    if layout.is_waiting_page_url(root, tool_input.get("url"), any_form):
        return root
    slug = tool_input.get("slug")
    unmatched = isinstance(slug, str) and slug and not layout.names_a_registered_artifact(root, slug)
    return root if unmatched and layout.waiting_page(root) != "unknown" else None


def names_no_artifact(url):
    """True when `url` names no artifact (no string, empty, or a bare .../artifact/ link), by lint/layout.py artifact_id."""
    return not _layout().artifact_id(url)


def has_waiting_page(cwd):
    """True when cwd's repo has a waiting page (lint/layout.py, the one home); a repo with no page reads as unknown."""
    root = _git_root_of(cwd)
    return bool(root) and _layout().waiting_page(root) != "unknown"


def design_file_problems(writes, root):
    """[(doc_id, slug, sentence)] for each `designs` entry in `writes` (design_writes' picture writes) that has no
    `file`, or whose `file` lint/layout.py mockup_home_problem refuses against this machine's home. The sentence names
    the design folder and the field, never the refused path. An entry that is no dict has no file. Judges the shape
    only: it does not ask origin, and starts no process (rule mockup-home)."""
    layout = _layout()
    found = []
    for _op, doc_id, data in design_writes(writes):
        designs = data.get("designs")
        for entry in designs if isinstance(designs, list) else []:
            entry = entry if isinstance(entry, dict) else {}
            problem = layout.mockup_home_problem(root, entry.get("file"))
            if problem:
                found.append((doc_id, str(entry.get("slug") or "?"), problem))
    return found


def is_waiting_page(tool_input, cwd, any_form=False) -> bool:  # glossary-ok: the name main already uses
    """True when the call's url is this repo's waiting page (`any_form`: see waiting_page_root)."""
    return waiting_page_root(tool_input, cwd, any_form) is not None  # glossary-ok: the name main already uses


# ------------------------------------------------------------------ a parked line's id (decision parked-line-id)
#
# The page turns off Unpark and Drop on a `meta/page.parked` line with no id of its own (page.html parkItems).
PARK_RULE = "parked-line-id"
PARK_REASON = ("The page turns off Unpark and Drop on a parked line with no id, or with an id that another "
               "line has. Give every line in this write its own slug id; a write that removes one line carries the "
               "ids of all the rest. (decision parked-line-id, a parked line carries its own id)")


def park_id_hit(op, data) -> str:
    """The matched text when this set or update of meta/page carries a `parked` list with a line the page cannot
    act on. A write with no `parked` or a null one, and an update that deletes the list, pass."""
    if not isinstance(data, dict) or data.get("parked") is None:
        return ""
    parked = data["parked"]
    if op == "update" and isinstance(parked, dict) and parked.get("__delete__") is True:
        return ""
    if not isinstance(parked, list):
        return "parked is not a list"
    seen = set()
    for i, line in enumerate(parked):
        if not isinstance(line, dict):
            return "parked line %d is not an object" % i
        pid = line.get("id")
        if not isinstance(pid, str) or not pid:
            return "parked line %d has no id" % i
        if pid in seen:
            return "parked id %r repeats" % pid
        seen.add(pid)
    return ""


def _write_entries(tool_input):
    """The (op, entry) of each write of one ArtifactData call, a batch's writes or the call itself."""
    if tool_input.get("action") == "batch":
        return [(w.get("op"), w) for w in tool_input.get("writes") or [] if isinstance(w, dict)]
    return [(tool_input.get("action"), tool_input)]


def ask_writes(tool_input, cwd=""):
    """The (op, entry) writes of collection `asks` on this repo's waiting page. Only the reply judge reads them: no
    form rule judges an ask."""
    writes = [(op, e) for op, e in _write_entries(tool_input)
              if op in ITEM_OPS and e.get("collection") == WAITING_ASKS]
    return writes if writes and is_waiting_page(tool_input, cwd) else []  # glossary-ok: the name main already uses


def writer_item_writes(tool_input, cwd=""):
    """The (op, entry) item writes of this repo's waiting page that only the page writer may make (rule `page-writer-only`):
    a WRITER_OPS op on collection `items`, whether it is a call, a batch op or a mapped claude-artifacts db tool. Empty for a
    read, another collection or another page."""
    if not isinstance(tool_input, dict):
        return []
    writes = [(op, e) for op, e in _write_entries(tool_input) if op in WRITER_OPS and e.get("collection") == WAITING_ITEMS]
    return writes if writes and is_waiting_page(tool_input, cwd) else []  # glossary-ok: the name main already uses


WAITING_ANSWERS = "answers"  # the owner's answers, which the page writes on his press


def agent_answer_write(tool_input, cwd=""):
    """The `answers/<doc id>` this ArtifactData call writes or deletes on an artifact that may be a waiting page, else ""
    (rule agent-answer-write). Another repo's waiting page cannot be told from any other artifact, so from a git checkout
    every artifact counts, save one that cwd's repo registers as something else; an unread registry counts it too.
    A cwd in no checkout identifies no page."""
    if not isinstance(tool_input, dict):
        return ""
    layout = _layout()  # puts lint/ on the path for _transcript
    import _transcript
    written = [e for op, e in _write_entries(tool_input)
               if op in WRITER_OPS and WAITING_ANSWERS in _transcript._named_collections(e)]
    if not written:
        return ""
    root, url = _git_root_of(cwd), tool_input.get("url")
    if not root or (isinstance(url, str) and layout.names_a_registered_artifact(root, url)
                    and not layout.is_waiting_page_url(root, url, any_form=True)):
        return ""
    return "%s/%s" % (WAITING_ANSWERS, written[0].get("doc_id") or "?")


def page_item_hit(tool_input, cwd="", session_id=None):
    """((rule, matched), writes) for one ArtifactData call. `writes` are the (op, entry) item writes of
    this repo's waiting page, empty for a read, another collection or another page (such a write still gets the check for an option keyed none). The hit is the first
    write that a rule refuses, else ("", ""). A write of meta/page is judged for its parked list only; it is no
    item write, so it is never in `writes`."""
    if not isinstance(tool_input, dict):
        return PASS, []
    entries = _write_entries(tool_input)
    writes = [(op, e) for op, e in entries if op in ITEM_OPS and e.get("collection") == WAITING_ITEMS]
    metas = [(op, e) for op, e in entries
             if op in ("set", "update") and e.get("collection") == "meta" and e.get("doc_id") == "page"]
    if not (writes or metas):  # a read or another collection loads nothing more
        return PASS, []
    if not is_waiting_page(tool_input, cwd):
        # The cwd's page is unknown, or the url is another's: only the option-key check still reads the
        # write, and refuses only a key none. No writes return, so no other check or model review follows.
        return keyed_options_hit(writes, cwd), []
    for op, entry in metas:
        matched = park_id_hit(op, _write_data(entry, cwd))
        if matched:
            return (PARK_RULE, matched), writes
    for op, entry in writes:
        hit = item_hit(op, entry, cwd, session_id)
        if hit[0]:
            return hit, writes
    return PASS, writes


def keyed_options_hit(writes, cwd=""):
    """(rule, matched) for the first of `writes` that has the waiting-page decision shape (an `options`
    list) and an option keyed none, else ("", ""). Only the key none: the page reserves it, so it blocks the
    item. Judged whatever page the call names, since the page cannot be named reliably (another checkout's
    page, or a repo with no page key). Any other key, and any other shape, is no waiting-page item to this
    check, so it passes. A task, a note and a closed item pass, as in option_letter_hit."""
    for op, entry in writes:
        if op == "str_replace":  # carries no options: its shape, and so its page, is unseen
            continue
        data = _write_data(entry, cwd)
        options = data.get("options") if _open_decision(data) else None
        if isinstance(options, list) and any(_keyed_none(o) for o in options):
            return "option-letter-keys", NONE_KEY_HIT
    return PASS


def design_writes(writes):
    """The (op, doc_id, data) of each set or update in `writes` whose data carries a picture: a non-empty
    `designs` list, or an option with a `design`. Rule page-item-design reads only these, so a write with no
    picture never starts the checker."""
    found = []
    for op, entry in writes:
        data = _write_data(entry) if op in ("set", "update") else None
        if not isinstance(data, dict) or data.get("status") == "closed":  # a closed item is not drawn
            continue
        options = data.get("options")
        has_option = isinstance(options, list) and any(isinstance(o, dict) and o.get("design") for o in options)
        if data.get("designs") or has_option:
            found.append((op, entry.get("doc_id"), data))
    return found


def _judged_fragment(field):
    """True for a str_replace field the model review reads: `context`, `options`, or a subfield of `options`.
    The ArtifactData str_replace `field` is one top-level string key, so `steps` (a list) never reaches it."""
    return field in ("context", "options") or str(field).startswith("options.")


def judged_item_writes(writes, cwd=""):
    """The writes of a page item that the model review reads. A set or update is read as
    {"op", "doc_id", "data"} when it is not closed and either writes a decision (an update with no kind is
    read, as decision_form_hit cannot see the stored kind) that carries `options` or `context`, or writes a
    task that carries `context`, `steps` or `options`. A task is kind task, or any write that carries
    `steps`, since steps are task-only. A str_replace on `context` or `options` (a subfield too) is
    read as {"op", "doc_id", "field", "new_str"}: its new_str alone, never old_str, because the rest of the
    item is unseen. A write that names a `file_path` is read from it, a relative path against `cwd` (the
    payload's cwd, as page_item_hit reads it), so the review sees the data the guard judged."""
    judged = []
    for op, entry in writes:
        if op == "str_replace":
            if _judged_fragment(entry.get("field")) and isinstance(entry.get("new_str"), str):
                judged.append({"op": op, "doc_id": entry.get("doc_id"), "field": entry.get("field"),
                               "new_str": entry["new_str"]})
            continue
        data = _write_data(entry, cwd)
        if op not in ("set", "update") or not isinstance(data, dict) or data.get("status") == "closed":
            continue
        if data.get("kind") == "task" or data.get("steps"):
            if not (data.get("context") or data.get("steps") or data.get("options")):
                continue
        elif data.get("kind", "decision") != "decision" or not (data.get("options") or data.get("context")):
            continue
        judged.append({"op": op, "doc_id": entry.get("doc_id"), "data": data})
    return judged


def reply_item_writes(writes, cwd=""):
    """The writes of a page item or ask that the reply judge reads (decision page-reply-in-proportion). An update
    whose data carries a non-blank `reply` is read as {"op", "doc_id", "data"}, the data cut to `reply` and `lastAnswer`
    (the owner's words on an item), closed or not: an answer closes its item in the same write as its reply. A str_replace on `reply`
    is read as {"op", "doc_id", "field", "new_str"}: its new_str alone. `cwd` reads a `file_path`, as
    judged_item_writes does. A set is not read: it writes a whole document, a new item or a restore of the repo copy
    (republish.md), whose reply is no new reply and whose ask the live page does not hold yet. A session replies with
    update."""
    found = []
    for op, entry in writes:
        if op == "str_replace":
            if entry.get("field") == "reply" and isinstance(entry.get("new_str"), str) and entry["new_str"].strip():
                found.append({"op": op, "doc_id": entry.get("doc_id"), "field": "reply", "new_str": entry["new_str"]})
            continue
        data = _write_data(entry, cwd)
        if op != "update" or not isinstance(data, dict):
            continue
        if isinstance(data.get("reply"), str) and data["reply"].strip():
            found.append({"op": op, "doc_id": entry.get("doc_id"),
                          "data": {key: data[key] for key in ("reply", "lastAnswer") if key in data}})
    return found


# ------------------------------------------------------------------ an option's key is its position's letter
#
# docs/decisions/option-keys-are-letters.md, rule `option-letter-keys`, built against a named incident
# (incident in the record): the page shows an option by its position, so an option keyed a that sat second
# showed as B and the owner's answer was misread. The page's letter for index i is
# String.fromCharCode(65 + i % 26) (skills/waiting-page/page.html, symbol letterOf); the key is that letter
# in lowercase. The page reads the key "none" (symbol NONE, same file) as "none of these".
OPTION_NONE_KEY = "none"
# An option named in item text by a letter-and-digit key, as in "option e2": the word, then the key, both in
# any case, since the page shows the key's letter in capitals and Claude can write "Option E2". Only D12, a
# decision id, and t18, the owner's uniform-ruling topic id, are exempt, each in its own case. No shared
# constant lists record ids: lint/report_guard.py CITE_ID_RE holds D-ids only, and roadmap step ids such as
# c188 live on the roadmap branch, so a cell like A1, a lowercase id like c188 or a key like d4 reads as a key.
KEY_NAMED = re.compile(
    r"\b(?i:options?|picks?|keys?)[\s:(\[*_\"'`\u201c\u2018]+(?!D\d|t\d)(?i:[a-z])\d+\b")
LETTER_KEYS_REASON = ("Each option's key is the letter the page shows for its position, in lowercase. Key the "
                      "options a, b, c in the order shown, each once, never none, and name an option in the "
                      "item's text by that letter (option A, pick b), never by any other key. An option's "
                      "label carries no letter of its own: the page's key is the only letter, so a label "
                      "never opens with a tag such as B: or Option B.")

# A label's opening letter tag. Incident, Nov 1 16:12 CST: options keyed a-d carried the labels "B: ...",
# "D: ...", "A: ...", "C: ...", so the owner's answer letter named two options. Only an opening tag counts:
# `X:` `X)` `X.` `X]` before a space or end, `(X)`, `[X]`, a spaced dash after X, or the words "Option X". A
# letter word ("A rail"), "A/B", "AI-first", "B2B" and "E.g." are text, not tags.
LABEL_TAG = re.compile(r"""^\s*(?:\*\*)?(?:
    (?i:option)\s+(?P<word>[A-Za-z])(?![\w-])
    |\((?P<paren>[A-Za-z])\)
    |\[(?P<square>[A-Za-z])\]
    |(?P<plain>[A-Za-z])(?:\*\*)?(?:[:).\]](?=[\s*]|$)|\s[\u2014\u2013-]\s)
    )""", re.X)


def _letter_of(index: int) -> str:
    """The lowercase form of the page's letterOf for position `index`."""
    return chr(97 + index % 26)


def _item_text_fields(data):
    """The item's own text: title, context, why, each option's fields and each step."""
    out = [data.get(k) for k in ("title", "context", "why")]
    for o in data.get("options") if isinstance(data.get("options"), list) else []:
        out.append(_flat_text(o))
    for st in data.get("steps") if isinstance(data.get("steps"), list) else []:
        out.append(_flat_text(st))
    return [t for t in out if isinstance(t, str)]


def key_named_hit(texts) -> str:
    """The matched text when one of `texts` names an option by a letter-and-digit key, else ""."""
    for text in texts:
        m = KEY_NAMED.search(text)
        if m:
            return "item text names an option by a key: " + m.group(0)
    return ""


NONE_KEY_HIT = "option keyed none"


def _open_decision(data, kinds=("decision",)) -> bool:
    """True for the data of an open item of one of `kinds` (a decision by default). A missing kind is a decision.
    Any status but closed is open. A task, a note and a closed item are not judged by default. The one filter
    of option_letter_hit, keyed_options_hit and cross_repo_hit (kinds decision and task)."""
    return isinstance(data, dict) and data.get("kind", "decision") in kinds and data.get("status") != "closed"


def _keyed_none(option) -> bool:
    """True for an option keyed none, the key the page reserves for its own "none of these"."""
    return isinstance(option, dict) and option.get("key") == OPTION_NONE_KEY


def option_letter_hit(op: str, data) -> str:
    """The matched text when this write of a waiting-page decision keys an option by anything but its
    position's letter, has a label that opens with another letter's tag, or names an option in its text by a
    letter-and-digit key. A task, a note and a
    closed item pass; an update that carries no `options` has no keys to judge."""
    if not _open_decision(data):
        return ""
    options = data.get("options")
    if isinstance(options, list):
        seen = set()
        for i, o in enumerate(options):
            key = o.get("key") if isinstance(o, dict) else None
            if not isinstance(key, str):
                return "option with no string key"
            if _keyed_none(o):
                return NONE_KEY_HIT
            if key in seen:
                return "option key that repeats"
            seen.add(key)
            if key != _letter_of(i):
                return "option key that is not its position's letter"
            m = LABEL_TAG.match(o.get("label")) if isinstance(o.get("label"), str) else None
            if m and next(v for v in m.groupdict().values() if v).lower() != key:
                return "option label that opens with a letter tag other than its key: " + m.group(0).strip()
    return key_named_hit(_item_text_fields(data))


# ------------------------------------------------------------------ an option keeps the letter it was shown with
#
# docs/decisions/option-keys-are-letters.md, rule `option-letters-frozen`, ruling R60 (roadmap r60, owner 15:07 CST
# Nov 12), built against a named incident (incident in the record): triage reordered item 646 after the chat question
# went out, so chat a became page b, and the owner's "a" could have been filed as the opposite pick. option_letter_hit
# cannot see that: after the swap each key is still its position's letter. The item therefore carries `shown`, the
# options as first shown, in order, each as {key, id, label}. A later write keeps each shown position's key and id,
# may add a `note` to an option, and may append options when `shown` is extended by them. Each option carries a unique
# `id` that a stored answer records, so a later move of the letters cannot change which option the owner meant
# (page_grant.py holds such an answer for his word). The label may be reworded (owner, Nov 15 2026, evening CST: a is
# apple and b is banana, never a is banana): the letter's meaning is its key and id, not its wording. A reword that
# lands on another shown position's label is a swap that kept the ids, so it is refused.
FROZEN_RULE = "option-letters-frozen"
FROZEN_REASON = ("An option keeps the letter it was first shown with. Carry `shown`, the options as first shown, in "
                 "order, each as {key, id, label}. Give each option a short unique `id` that is never a lone letter. "
                 "Keep each shown option's key, id and position: never reorder or drop one. "
                 "A label may be reworded to say the same option in new words: keep it non-empty text, and never give it "
                 "another shown option's wording. "
                 "A rule-driven change adds a `note` to the option and moves nothing. A new option goes at the end, and `shown` gets it on the same write. "
                 "(decision option-keys-are-letters, ruling R60: an option keeps its letter and carries an id)")
SHOWN_FIELDS = ("key", "id", "label")


def _option_id_hit(options) -> str:
    """The matched text when an option has no non-empty string id, an id that is a lone letter, or an id another option
    already has, else "". A lone letter would read as a key."""
    seen = set()
    for i, option in enumerate(options):
        found = option.get("id") if isinstance(option, dict) else None
        if not isinstance(found, str) or not found.strip():
            return "option %s has no id" % _letter_of(i)
        if re.fullmatch(r"[A-Za-z]", found):
            return "option %s has an id that is a lone letter" % _letter_of(i)
        if found in seen:
            return "option %s has an id that repeats" % _letter_of(i)
        seen.add(found)
    return ""


def _shown_entry(entry):
    """(key, id) of one shown entry or option, else None when it is no mapping. The label is judged apart: it may be
    reworded."""
    return tuple(entry.get(f) for f in ("key", "id")) if isinstance(entry, dict) else None


def _label_form(label) -> str:
    """The label as compared between options: trimmed and case-folded, so "blue" reads as "Blue"."""
    return label.strip().casefold()


def frozen_letters_hit(op: str, data) -> str:
    """The matched text when this write of an open waiting-page decision that carries `options` breaks the freeze:
    an option with no unique id (or an id that is a lone letter), no `shown` list, an option at a shown position
    that differs from the shown entry in key or id, an option whose label is no non-empty string or is the label
    shown at another position, fewer options than shown, or a `shown` shorter than the options (an appended option
    is shown on the same write). A task, a note, a closed item and a write with no
    `options` pass. The stored item is unseen: a write that carries `shown` is trusted, as the record says."""
    if not _open_decision(data) or "options" not in data:
        return ""
    options = data["options"]
    if not isinstance(options, list):
        return "options is not a list: the write would drop every option unjudged"
    hit = _option_id_hit(options)
    if hit:
        return hit
    shown = data.get("shown")
    if not isinstance(shown, list) or any(not isinstance(entry, dict) for entry in shown):
        return "the options carry no shown list"
    if len(options) < len(shown):
        return "option %s is missing: fewer options than shown" % _letter_of(len(options))
    for i, entry in enumerate(shown):
        if _shown_entry(options[i]) != _shown_entry(entry):
            return "option %s differs from the option shown at its letter" % _letter_of(i)
    shown_labels = [_label_form(e["label"]) if isinstance(e.get("label"), str) else None for e in shown]
    for i in range(len(shown)):
        label = options[i].get("label")
        if not isinstance(label, str) or not label.strip():
            return "option %s has no label text" % _letter_of(i)
        if any(_label_form(label) == other for at, other in enumerate(shown_labels) if at != i):
            return "option %s carries the wording shown for another letter" % _letter_of(i)
    if len(shown) != len(options):
        return "shown holds fewer options than the write carries: extend shown with each appended option"
    return ""


# ------------------------------------------------------------------ the page's option letters mean the chat's
#
# docs/decisions/option-keys-are-letters.md, rule `option-labels-match-chat`, built against a named incident
# (incident in the record): a question sent to the chat and the page is two static copies of one option list,
# so a letter on one can name another option than the same letter on the other. A chat question cites its item
# in a line "Page item: <id>" and writes each option as "a) <text>". A write of that item whose option label for
# a letter differs from the chat's text for that letter is refused. Letters are positions, as in
# option_letter_hit.
# A cite is anywhere in a line (it may end a sentence). Without the colon it counts as a cite when the id has a digit
# or a hyphen, so prose such as "this page item has" is no cite. A colon-less cite of the written item's own id counts
# too, whatever the id (CHAT_LOOSE_CITE, read by `_cites`).
PAGE_ITEM_CITE = re.compile(r"Page item(?:[ \t]*:|[ \t]+(?=[^\s*_`]*[-\d]))[ \t*_`]*([^\s*_`]+)", re.I)
CHAT_LOOSE_CITE = re.compile(r"Page item[ \t]+[ \t*_`]*([^\s*_`]+)", re.I)
# An option line opens with its letter as "a)", "a.", "a:", "**A**", "**A** <dash> ", "**a**)", "A <dash> " or
# "Option A:", then the text. After `)` the space may be left out ("a)Blue"). A spaced dash after a bold letter is the
# separator, not text, so "**A** \u2014 Blue" reads as "Blue".
CHAT_OPTION_LINE = re.compile(
    r"^[ \t>*-]*\**(?:[Oo]ption[ \t]+)?\(?([A-Za-z])"
    r"(?:\*\*[).:][ \t]+|\)\**[ \t]*|[.:]\**[ \t]+|\*\*[ \t]+(?:[\u2014\u2013-][ \t]+)?|[ \t]+[\u2014\u2013-][ \t]+)"
    r"(\S.*)$", re.M)
# A line of one letter, a space and text ("A Blue"). It is no option line: reading it as one would read prose as
# options. A page option's letter that opens such a line, with no option line of its own, is noted.
CHAT_BARE_LINE = re.compile(r"^[ \t>*-]*\**\(?([A-Za-z])[ \t]+(\S.*)$", re.M)
CHAT_TAIL_BYTES = 1 << 20  # how far back from the transcript's end the cited chat question is looked for
LABELS_REASON = ("A question sent to the chat and the page carries the same option text in the same order, so "
                 "a letter means one option on both. On an item not yet shown, rewrite its options to match the chat "
                 "question (or ask the chat question again with the page's text), then write the item "
                 "again. On an item already shown, add a `note` and write the new options after the shown ones. "
                 "(decision option-keys-are-letters, a letter names the same option in the chat "
                 "and on the page)")


FOLD_MARKS = str.maketrans({"\u2019": "'", "\u2018": "'", "\u2014": "-", "\u2013": "-"})


def _fold(text) -> str:
    """Lowercase, markdown marks dropped, whitespace folded, curly apostrophes and em or en dashes made plain, a
    closing sentence mark cut: the form two option texts are compared in."""
    plain = re.sub(r"[*_`]", "", str(text)).translate(FOLD_MARKS).lower()
    return " ".join(plain.split()).rstrip(".,;:!")


def _chat_short_form(chat, page) -> bool:
    """True when the folded chat text equals the folded page label, or is the label's start up to a word boundary.
    The chat may be the shorter one (owner, 12:35 CST Nov 8: "A and B mean the same"); the page never is."""
    if not page.startswith(chat):
        return False
    return len(page) == len(chat) or not page[len(chat)].isalnum()


def _cited_ids(text) -> set:
    """The page item ids a text cites with "Page item: <id>"."""
    return {m.group(1).rstrip(".,;:)") for m in PAGE_ITEM_CITE.finditer(text)}


def _cites(text, item_id) -> list:
    """The cites in `text`, in order: each PAGE_ITEM_CITE match, plus each colon-less "Page item <id>" whose id is
    `item_id` itself (a one-word id has no digit or hyphen to tell it from prose, but the written item's own id does)."""
    found = {m.start(): m for m in PAGE_ITEM_CITE.finditer(text)}
    for m in CHAT_LOOSE_CITE.finditer(text):
        if m.group(1).rstrip(".,;:)") == item_id:
            found.setdefault(m.start(), m)
    return [found[k] for k in sorted(found)]


def _owned(text, item_id, pattern) -> list:
    """The matches of `pattern` (a line pattern) that belong to page item `item_id` in `text`. A reply writes its
    cites on one side of their options. When an option line comes before the first cite and none comes after the last
    cite, each cite sits under its options: it owns the lines between the cite before it (or the text's start) and
    itself. Else each cite owns the lines after its own line, up to the next cite. Either way two questions in one
    reply read apart. The side is read per reply, not per cite, from the option lines CHAT_OPTION_LINE reads: the
    text between two cites reads the same in both shapes, and only the reply's ends tell them apart."""
    cites = _cites(text, item_id)
    options = list(CHAT_OPTION_LINE.finditer(text))
    if not cites:
        return []
    under = bool(options) and options[0].start() < cites[0].start() and options[-1].start() < cites[-1].start()
    owned = []
    for i, cite in enumerate(cites):
        if cite.group(1).rstrip(".,;:)") != item_id:
            continue
        if under:
            start, end = (cites[i - 1].end() if i else 0), cite.start()
        else:
            # A line starts at a line start, so one that starts before the cite's end is on the cite's own
            # line, or above it, and is not this cite's.
            start, end = cite.end(), (cites[i + 1].start() if i + 1 < len(cites) else len(text))
        owned.extend(m for m in pattern.finditer(text) if start <= m.start() < end)
    return owned


def _own_option_lines(text, item_id) -> dict:
    """{letter: text} of the option lines that belong to page item `item_id` in `text` (see `_owned`)."""
    lines = {}
    for m in _owned(text, item_id, CHAT_OPTION_LINE):
        lines.setdefault(m.group(1).lower(), m.group(2))
    return lines


def _own_bare_letters(text, item_id) -> dict:
    """{letter: line} of the lines owned by `item_id` that open with one letter, a space and text ("A Blue") and
    are no option line CHAT_OPTION_LINE reads."""
    read = {m.start() for m in CHAT_OPTION_LINE.finditer(text)}
    lines = {}
    for m in _owned(text, item_id, CHAT_BARE_LINE):
        if m.start() not in read:
            lines.setdefault(m.group(1).lower(), m.group(0).strip())
    return lines


class UnreadChat(ValueError):
    """The chat cites the item and writes a line the check cannot read as an option. The guard allows the write and
    logs one `noted` line (hooks/guard_pages.py data_tool_label_hit)."""


def unread_chat_line(item_id, options, chat_text) -> str:
    """The first chat line for `item_id` that opens with the letter of a page option the chat writes no option line
    for, in the form "A Blue" (CHAT_BARE_LINE), else "". It reads the page's letters only, so prose that opens with
    another single letter, such as "I recommend b.", is no hit."""
    if not isinstance(chat_text, str) or not isinstance(options, list) or not isinstance(item_id, str):
        return ""
    have = _own_option_lines(chat_text, item_id)
    letters = {_letter_of(i) for i in range(len(options))}
    for letter, line in _own_bare_letters(chat_text, item_id).items():
        if letter in letters and letter not in have:
            return line
    return ""


def chat_page_label_hit(item_id, options, chat_text) -> str:
    """The refusal text when `chat_text` cites page item `item_id` ("Page item: <id>") and writes an option line
    ("a) <text>") whose text differs from the label of the option at that letter's position in `options`, else "".
    Texts are compared folded, and equal when the chat text is the label or its start up to a word boundary (only
    the chat may shorten a label). When the chat writes two or more letters, a page option at a letter it does not
    write is refused too. A chat that cites no item or another one, a chat that writes one letter only, and a label
    or line with no text pass."""
    if not isinstance(chat_text, str) or not isinstance(options, list) or not isinstance(item_id, str):
        return ""
    lines = _own_option_lines(chat_text, item_id)
    for i, option in enumerate(options):
        letter = _letter_of(i)
        label = option.get("label") if isinstance(option, dict) else None
        if not isinstance(label, str):
            continue
        if letter not in lines:
            if len(lines) >= 2 and _fold(label):
                return "option %s: the page has it, the chat question writes no option %s" % (letter, letter)
            continue
        tag = LABEL_TAG.match(label)
        page = _fold(label[tag.end():] if tag else label)
        chat = _fold(lines[letter])
        if page and chat and not _chat_short_form(chat, page):
            return "option %s: the page says %r, the chat says %r" % (letter, label.strip(), lines[letter].strip())
    return ""


def chat_text_citing(transcript_path, item_id, options=None) -> str:
    """The newest assistant text in the transcript's last CHAT_TAIL_BYTES that cites page item `item_id` and writes
    option lines for it, else "". A later text that only mentions the item is no question and is passed over. When no
    text writes option lines and `options` is given, the newest text whose line for the item is a bare "A Blue" form
    for one of the page's letters (unread_chat_line) stands in, so the caller can note it. Raises OSError when the
    file cannot be read."""
    lint = os.path.join(HERE, "..", "lint")
    if lint not in sys.path:
        sys.path.append(lint)
    import _transcript
    bare = ""
    for rec in _transcript.tail_records(transcript_path, CHAT_TAIL_BYTES):
        if rec.get("type") != "assistant" or rec.get("isSidechain"):
            continue
        blocks = (rec.get("message") or {}).get("content")
        for b in blocks if isinstance(blocks, list) else []:
            text = b.get("text") if isinstance(b, dict) and b.get("type") == "text" else None
            if not isinstance(text, str):
                continue
            if _own_option_lines(text, item_id):
                return text
            if not bare and options is not None and unread_chat_line(item_id, options, text):
                bare = text
    return bare


LABELS_UNKNOWN = "unknown"  # the rule slot of a verdict that could not be read: the caller allows and notes it


def page_label_hit(writes, transcript_path, cwd=""):
    """(rule, matched) for the first set or update in `writes` whose open-decision options carry a label that
    differs from the chat's text for its letter (chat_page_label_hit), else ("", ""). The transcript is read
    only for a write that carries options, and only as far back as CHAT_TAIL_BYTES. It never raises: a write that
    carries options when the payload names no transcript, a transcript that cannot be read, and a chat line for an
    item that reads as no option line (unread_chat_line, checked after every write is judged) each give
    (LABELS_UNKNOWN, the reason), which the caller allows and notes."""
    try:
        return _page_label_hit(writes, transcript_path, cwd)
    except Exception as err:  # an unreadable transcript, no path, or UnreadChat (a ValueError): unknown, not a raise
        return LABELS_UNKNOWN, type(err).__name__ + ": " + str(err)


def _page_label_hit(writes, transcript_path, cwd=""):
    unread = ""
    for op, entry in writes:
        if op not in ("set", "update"):
            continue
        data = _write_data(entry, cwd)
        options = data.get("options") if _open_decision(data) else None
        item_id = entry.get("doc_id")
        if not isinstance(options, list) or not isinstance(item_id, str):
            continue
        if not isinstance(transcript_path, str) or not transcript_path:
            raise ValueError("no transcript_path in the payload")
        chat = chat_text_citing(transcript_path, item_id, options)
        hit = chat_page_label_hit(item_id, options, chat)
        if hit:
            return LABELS_RULE, hit
        unread = unread_chat_line(item_id, options, chat) if not unread else unread
    if unread:
        raise UnreadChat("a chat line for the item that is no option line the check reads: %r" % unread[:60])
    return PASS


# ------------------------------------------------------------------ a reworked item is not answered on the page
#
# docs/decisions/rework-leaves-page.md, rule `rework-off-page`, built against a named incident (incident in
# the record): an item whose options were being reworked stayed open, so the owner could answer options about
# to change. Any item text counts, and a str_replace is judged on the text it adds.
REWORKED = re.compile(r"\b(?:being\s+re-?worked|under\s+re-?work)\b", re.I)
REWORK_REASON = ("An open item is for the owner to answer now, so it never says its options are being "
                 "reworked. Close the item with a home that names the rework, and add a fresh item when the "
                 "options are ready.")


def reworked_hit(texts) -> str:
    """The matched text when one of `texts` says the item is being reworked, else ""."""
    for text in texts:
        m = REWORKED.search(text)
        if m:
            return "item text says it is being reworked: " + m.group(0)
    return ""


def rework_off_page_hit(data) -> str:
    """The matched text when this write puts "being reworked" in the item's text with no status closed."""
    if not isinstance(data, dict) or data.get("status") == "closed":
        return ""
    return reworked_hit(_item_text_fields(data))


# ------------------------------------------------------------------ an item field the page renders
#
# docs/decisions/item-field-rendered.md, rule `item-field-rendered`, built against a named incident
# (incident in the record): 37 live items carried `reply` and the page drew none. A write of a waiting
# item names only top-level fields that the page's own block lists, <script type="application/json"
# id="itemFields">. That block is the one list: this code reads it and holds no copy.
ITEM_FIELDS_SEAM = "GUARD_ITEM_FIELDS_PAGE"
ITEM_FIELDS_PAGE_PARTS = ("skills", "waiting-page", "page.html")


def __getattr__(name):
    """ITEM_FIELDS_PAGE, the page's path, derived from the parts on each read: use_hooks_home moves the install
    root after import, so a path computed once would go stale. The parts are the one copy of the list."""
    if name == "ITEM_FIELDS_PAGE":
        return install_path(*ITEM_FIELDS_PAGE_PARTS)
    raise AttributeError("module " + repr(__name__) + " has no attribute " + repr(name))

ITEM_FIELD_REASON = ("The waiting page draws only the top-level item fields that its itemFields block "
                     "lists (skills/waiting-page/page.html). Draw the field on the page and add it to "
                     "that block, or leave it out of the write. An update may remove a stored field "
                     "with {\"__delete__\": true}. "
                     "(decision item-field-rendered, a waiting item names only fields the page draws)")


def _page_block(path, block_id):
    """The JSON in the page's <script> block `block_id`, found with an HTML parser (script text is data, so a
    string or a template literal holds no block). None when the file, the block or its JSON does not read."""
    class Block(HTMLParser):
        text, done = None, False

        def handle_starttag(self, tag, attrs):
            if tag == "script" and self.text is None and dict(attrs).get("id") == block_id:
                self.text = []

        def handle_data(self, data):
            if self.text is not None and not self.done:
                self.text.append(data)

        def handle_endtag(self, tag):
            if tag == "script" and self.text is not None:
                self.done = True

    try:
        with open(path, encoding="utf-8") as f:
            block = Block()
            block.feed(f.read())
            block.close()
        return json.loads("".join(block.text or []))
    except Exception:
        return None


def _item_fields(path):
    """The list in the page's itemFields block. None when it does not read, and when the list is empty: a block
    that names no field is not a list to judge by."""
    fields = _page_block(path, "itemFields")
    return fields if isinstance(fields, list) and fields and all(isinstance(x, str) for x in fields) else None


# A field the page lists and draws, but only the page writes: the owner's Mark read sets `dismissed` with update (step ask-phase-out).
# A session's write that names it is refused, so no session hides an item the owner has not read. The page draws the field
# already, so the refusal gives its own reason, not the generic one that says to draw it.
PAGE_ONLY_ITEM_FIELDS = ("dismissed",)
PAGE_ONLY_MARK = " (the page's Mark read writes it)"
PAGE_ONLY_REASON = ("Only the page's Mark read writes dismissed. The owner's press sets it, and Mark unread clears it. "
                    "A session write never names it, on any route: leave it out of the write. "
                    "(decision item-field-rendered, a waiting item names only fields the page draws)")


def item_field_hit(op, entry, data) -> str:
    """The matched text when this write of a waiting item names a top-level field outside the page's
    itemFields block. An update may remove a field with {"__delete__": true}. A str_replace names its
    field in `field`. A page with no readable block, or an empty one, reads as unknown, and the write passes."""
    fields = _item_fields(os.environ.get(ITEM_FIELDS_SEAM) or install_path(*ITEM_FIELDS_PAGE_PARTS))
    if op == "str_replace":
        field = entry.get("field")
        top = field.split(".", 1)[0] if isinstance(field, str) else ""
        if top in PAGE_ONLY_ITEM_FIELDS:
            return "str_replace on " + top + PAGE_ONLY_MARK
        return "str_replace on " + top if fields is not None and top and top not in fields else ""
    if isinstance(data, dict):
        for key in data:
            if key in PAGE_ONLY_ITEM_FIELDS:
                return "field " + str(key) + PAGE_ONLY_MARK
    if fields is None or not isinstance(data, dict):
        return ""
    for key, value in data.items():
        if key in fields or (op == "update" and isinstance(value, dict) and value.get("__delete__") is True):
            continue
        return "field " + str(key)
    return ""


# An item's `n` is the number the owner answers by. The page's own rule for it is `typeof it.n === "number" &&
# isFinite(it.n)` (skills/waiting-page/page.html, function problem()); an item that fails it shows "This item has
# no number, so it cannot be answered". `page_number` follows that rule and no other, so the guard and the page agree.
# Rule item-field-rendered, its own reason: the matched text ends with N_MARK, and guard.py prints N_REASON for it.
N_MARK = " (n must be a number)"
N_REASON = ("An item's `n` is a number such as 929, not the text \"929\". The page cannot let the owner answer an "
            "item whose `n` is not a number, and a new item needs one. Write `n` as a JSON number. "
            "(decision item-field-rendered, a waiting item names only fields the page can draw and read)")


def n_lead(matched) -> str:
    """The write to fix first, ahead of a correction: the item id and what is wrong in it, from `matched`. A batch holds
    up to 50 writes, so the posted reason must say which one. guard.py joins it to a PAGE_REASONS text, so
    the refusal audit still reads that subscript at the call."""
    found = str(matched)
    if found.endswith(N_MARK):
        found = found[:-len(N_MARK)]
    return "Fix this write: %s. " % found


def page_number(value) -> bool:
    """True when `value` passes the page's rule for n: a number that isFinite. A bool is no number in JSON."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:  # an int past float range: the page reads it as Infinity
        return False


def item_n_hit(op, entry, data) -> str:
    """The matched text when this write of a waiting item leaves n as no number: a set with no n or a bad n, an
    update that names a bad n, or a str_replace on n (it can only give text). An update that does not name n passes.
    Data that did not read (`data` not a dict) is unknown and passes."""
    item = str(entry.get("doc_id") or "?")[:80]
    if op == "str_replace":
        field = entry.get("field")
        if isinstance(field, str) and field.split(".", 1)[0] == "n":
            return "item %s: str_replace on n%s" % (item, N_MARK)
        return ""
    if not isinstance(data, dict):
        return ""
    if "n" not in data:
        return "item %s: a new item has no n%s" % (item, N_MARK) if op == "set" else ""
    if page_number(data["n"]):
        return ""
    return "item %s: n is %s%s" % (item, json.dumps(data["n"], default=str)[:40], N_MARK)


# ------------------------------------------------------------------ the chat question box


def _option_text(option, key) -> str:
    return option.get(key) if isinstance(option.get(key), str) else ""


def chat_hit(tool_input):
    """(rule, matched) for the first question of an AskUserQuestion input that breaks a rule, else
    ("", ""). A question with fewer than two options asks the owner no choice and passes."""
    for ask in box_records(tool_input):
        hit = _first_hit(ask, BOX_CHECKS)
        if hit[0]:
            return hit
    return PASS


# ------------------------------------------------------------------ two items code reads before the question judge's model call
#
# Owner, 23:58 CST Dec 12, 2026 (decision question-reviewer-agent-hook): of the question judge's refusals, the bare "item N"
# or "feature N" pointer (judge item 6) and the missing recommendation (item 7) are plain words in the text, so code refuses
# them with no model call. Each returns a miss that the form rule (question-form) carries. The model still reads any other
# pointer outside the box, such as "my earlier message". A page decision already needs a valid `recommended` and `why`
# (recommendation_miss), so only a chat box needs the recommendation check.
POINTER_FROM = "2026-12-13T00:00:00-06:00"  # a set of an item added before this is not judged, so a rebuild of old items passes
# "item 12", "items 3", "feature 4", "item #7". A gloss starts right after the number: a bracket, a comma, a colon, a dash or a quote.
BARE_POINTER = re.compile(r"\b(?:items?|features?)[ \t]*#?[ \t]*\d+\b(?![ \t]*[(,:\u2014\u2013\"\u201c]|[ \t]+-[ \t])", re.I)
# A source line cites its source by id in the form the owner's rulings use ("Based on (ruling): owner, item 1122 pick c"), and the
# box's "Page item:" line names the item it moved to: neither is a pointer the reader must open.
POINTER_EXEMPT_LINE = re.compile(r"^[ \t]*(?:[-*+][ \t]+)?(?:\*\*)?(?:Based on|Page item)\b", re.I)
POINTER_MISS = ("%s points outside the question: the owner reads the question alone, so say what it is in plain words, or "
                "follow it with a bracket or a comma and what it names")
RECOMMEND_WORD = re.compile(r"recommend", re.I)
NO_RECOMMENDATION_MISS = ("no option is recommended: end the label of the one option you recommend with (Recommended)")


# Words that say nothing about what a pointer names: the rest of the sentence after "item 12" holds no word of 4+ letters
# outside this list, so the owner still has to open the item ("see item 12 for details", "item 12 is still open").
POINTER_FILLER = frozenset("""still open closed answered done settled ruled decided pending waiting there here above below
    details detail more this that same also already with from about what when then says said pick picks picked reply answer
    answers please thanks next first last have been were will would should could before after again just only""".split())
SENTENCE_END = re.compile(r"[.;!?](?:\s|$)")


# A pointer that opens its sentence (after a bullet, a form label or "and"/"but") is the sentence's subject, so the words
# after it can say what it is. A pointer in the middle of a sentence ("See item 92 for the ruling") is an object, and still points.
SENTENCE_LEAD = re.compile(r"^[\s>*+-]*(?:[\w ()]{1,20}:\s*)?(?:(?:and|but|also|so|now|then)\s+)?$", re.I)


def _glossed(before, rest) -> bool:
    """True when the pointer opens its sentence (`before` is the text ahead of it on its line) and the rest of that
    sentence holds a word of 4+ letters that is no POINTER_FILLER word, such as "Item 12 covers the spawn judge": the
    plain words say what it is."""
    ends = list(SENTENCE_END.finditer(before))
    if not SENTENCE_LEAD.match(before[ends[-1].end():] if ends else before):
        return False
    end = SENTENCE_END.search(rest)
    words = re.findall(r"[A-Za-z]{4,}", rest[:end.start()] if end else rest)
    return any(word.lower() not in POINTER_FILLER for word in words)


def bare_pointer(text) -> str:
    """The first bare pointer ("item 12", "feature 3" with no gloss right after it, and no plain words after it that say
    what it is as the subject of its sentence) in `text`, else "". Code spans, and the lines POINTER_EXEMPT_LINE names,
    are not read."""
    for line in _masked(str(text)).split("\n"):
        if POINTER_EXEMPT_LINE.match(line):
            continue
        for found in BARE_POINTER.finditer(line):
            if not _glossed(line[:found.start()], line[found.end():]):
                return found.group(0)
    return ""


def pointer_miss(texts) -> str:
    """The POINTER_MISS text for the first of `texts` that holds a bare pointer, else ""."""
    for text in texts:
        found = bare_pointer(text)
        if found:
            return POINTER_MISS % ("`%s`" % found)
    return ""


def page_pointer_hit(op: str, data) -> str:
    """The pointer miss for a page write of a decision or task, over the fields the owner reads (`context`, `why`, `steps`,
    `options`); never his `lastAnswer`. A closed item passes, and so does a `set` added before POINTER_FROM."""
    if not _open_decision(data, ("decision", "task")):
        return ""
    if op == "set" and data.get("added") not in (None, "") and not _added_after_cutoff(data["added"], POINTER_FROM):
        return ""
    fields = [data.get(field) for field in ("context", "why", "steps")] + [_unsourced_options(data.get("options"))]
    return pointer_miss(_all_strings(fields))


def chat_recommendation_miss(ask) -> str:
    """NO_RECOMMENDATION_MISS when no option label or description of a box QuestionRecord, and not its question text, holds the word
    recommend, else ""."""
    texts = [ask.text] + [text for o in ask.options for text in (o.label, o.description)]
    return "" if any(RECOMMEND_WORD.search(text) for text in texts) else NO_RECOMMENDATION_MISS


# ------------------------------------------------------------------ a decision on another repo is checked with that repo
#
# docs/decisions/cross-repo-question-checked.md, rule `question-checked-with-repo`, built against a named incident
# (incident in the record): triage filed another repo's design questions on this repo's page, ones the owner had
# already ruled on. An open decision or task names its `repo` (owner/name). A repo other than the page's needs
# `checked_with`, the session id of that repo's session that said the owner has not ruled, never the item's own owner.
# The check keys on fields, never on words (decision predicate-is-the-act).
CROSS_REPO_RULE = "question-checked-with-repo"
CROSS_REPO_REASON = ("An open decision or task on the waiting page names its `repo` (owner/name). A repo other than "
                     "the page's own needs `checked_with`: the session id of that repo's triage, coordinator or "
                     "owner's-computer session that said the owner has not ruled. "
                     "(decision cross-repo-question-checked, a question on another repo is checked with that repo)")
_PAGE_SKILL_DIR = os.path.join(HERE, "..", "skills", "waiting-page")


def _page_repo(cwd):
    """`owner/name` of the origin of the checkout at cwd, lowercased, else None (no cwd, no checkout, no origin).
    One read of git's config file, no process."""
    root = _git_root_of(cwd) if cwd else None
    return _layout().repo_name(root) if root else None


CROSS_REPO_FIELDS = ("repo", "checked_with")
CROSS_REPO_EDIT_REASON = ("A str_replace on `repo` or `checked_with` changes the cross-repo check, which a "
                          "str_replace cannot show. Send an update that carries both `repo` and `checked_with`.")
CROSS_REPO_UPDATE_REASON = ("An update that carries `checked_with` and no `repo` cannot be judged: the stored `repo` "
                            "is unseen. Send an update that carries both `repo` and `checked_with`.")


def off_page_repo(repo, page_repo) -> bool:
    """True when `repo` is a string that differs from the page's repo (compared in lower case) and the page's repo is known. An unknown
    page repo, or a `repo` that is no string, is not told apart. The one comparison of an item's repo to the page's:
    cross_repo_hit, home_step_hit and stale_pages.found_false_lines call it."""
    return bool(page_repo) and isinstance(repo, str) and repo.lower() != page_repo.lower()


def cross_repo_hit(op, data, page_repo, session_id=None):
    """The reason when this write of an open decision or task names no repo, a repo that is not owner/name, a repo
    off the page's own without a session-shaped `checked_with`, or a `checked_with` that is the session in its
    `owner` or the writer's own `session_id`; else None. `repo` is required whether or not the page's repo is
    known; with it unknown only the compare is skipped. An update is judged only when it carries `repo`, and one
    that carries `checked_with` without `repo` is refused; a str_replace (item_hit judges its field) and a closed
    item pass. `session_id` is the writer's cloud record id (session_<x>), None for a local session, whose own
    `local_<uuid>` is read from the env here."""
    if op not in ("set", "update") or not _open_decision(data, ("decision", "task")):
        return None
    if op == "update" and "repo" not in data:
        return CROSS_REPO_UPDATE_REASON if "checked_with" in data else None
    if _PAGE_SKILL_DIR not in sys.path:
        sys.path.append(_PAGE_SKILL_DIR)
    from stale_pages import REPO_NAME
    repo = data.get("repo")
    own = "Add `repo`: \"%s\" for a question on this page's own repo, or the repo the question is about." % page_repo \
        if page_repo else "Add `repo` (owner/name): the repo the question is about."
    if not repo:
        return "`repo` is missing. " + own
    if not (isinstance(repo, str) and REPO_NAME.fullmatch(repo) and not repo.lower().endswith(".git")):
        return "`repo` is not owner/name. " + own
    if not off_page_repo(repo, page_repo):
        return None
    checked = data.get("checked_with")
    if not (isinstance(checked, str) and SESSION_ID.fullmatch(checked)):
        return ("`repo` %s is not this page's repo, and `checked_with` is missing or not a session id. Ask that "
                "repo's triage, coordinator or owner's-computer session whether the owner has ruled, then write its "
                "session id in `checked_with`." % repo)
    named = checked.lower()  # a uuid in capitals is the same session
    writer = [own.lower() for own in (session_id, local_session_id(os.environ)) if own]
    if named in str(data.get("owner") or "").lower() or named in writer:
        return ("`checked_with` is the session that files this item. Write the session id of the %s session that "
                "checked, not the one that files the item." % repo)
    return None


# ------------------------------------------------------------------ stops: what Blocking counts is named in holds
#
# An item's `stops` lists what its answer stops (a lane slug, a PR number or a step id); the page sorts Blocking by the
# count and shows it on the card. `holds` says the same in words, so each entry must appear in it, or the count and the
# words drift apart (docs/design/session-role-sort-notes.md, ruling Q1).
STOPS_RULE = "stops-named-in-holds"
STOPS_REASON = ("`stops` lists what the owner's answer stops: one string per lane (\"lane fix-proxy\"), PR (\"PR #1201\") or "
                "step (\"step merge-queue\"), each once. `holds` names every entry in words, and `stops` needs `holds`. "
                "An update that sets `stops` carries `holds` too. (decision question-form, `stops` and `holds` say one thing)")
_STOPS_PR = re.compile(r"PR\s*#?\s*(\d+)", re.IGNORECASE)


def _holds_names(holds, entry) -> bool:
    """True when `holds` names `entry`. A PR is named by "#N" or "PR N" and not by a longer number; a lane or step by its slug,
    and not by a longer slug that starts with it (fix is not fix-proxy)."""
    pr = _STOPS_PR.fullmatch(entry)
    if pr:
        return re.search(r"(?:#|\bPR\s*#?)%s(?!\d)" % pr.group(1), holds, re.IGNORECASE) is not None
    parts = entry.split(None, 1)
    ref = parts[-1]
    return re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(ref), holds, re.IGNORECASE) is not None


def stops_hit(op, data) -> str:
    """The matched text when this write names `stops` that is not a list of distinct non-empty strings, has no `holds`,
    or holds an entry that `holds` does not name; else "". A write with no `stops`, an update that removes it, and a
    str_replace (the stored item is unseen) pass. An update that carries `stops` must carry `holds`; one that carries
    only `holds` passes, since the stored `stops` is unseen."""
    if op not in ("set", "update") or not isinstance(data, dict) or "stops" not in data:
        return ""
    stops, holds = data["stops"], data.get("holds")
    if op == "update" and isinstance(stops, dict) and stops.get("__delete__") is True:
        return ""
    if not isinstance(stops, list):
        return "stops is not a list"
    for entry in stops:
        if not isinstance(entry, str) or not entry.strip():
            return "stops entry %r is not a non-empty string" % (entry,)
    if len(set(stops)) < len(stops):
        return "stops repeats an entry: " + next(e for e in stops if stops.count(e) > 1)
    if not stops:
        return ""
    if not (isinstance(holds, str) and holds.strip()):
        return "stops with no holds"
    for entry in stops:
        if not _holds_names(holds, entry.strip()):
            return "stops entry %r is not named in holds" % entry
    return ""


# ------------------------------------------------------------------ an open item is placed
#
# Decision lucidity-design (Placement): an open item says where it sits and why, at the write. The page's
# placementForms block is the one list of the fields that place an item; tests/placement_cases.json ties this
# rule to the page's placementProblem.
PLACED_RULE = "item-placed"
# Set at merge. A `set` of an item added at or before this is not judged: `export_page.py --rebuild` and
# `--merge` send stored items as `set`, and page recovery must not depend on items written before the rule.
# For the same reason an `update` that carries an older `added` is no reopen: a real reopen sends `added` now.
PLACED_FROM = "2026-12-07T00:23:00-06:00"
PLACED_REASON = ("An open item on the page is placed by its own `rank`, a number, and `rankWhy`, one "
                 "sentence that says why it sits there (it may say it shares its group's priority). Write both in "
                 "the same call. (decision lucidity-design, an open item is placed)")
_PLACEMENT_KINDS = {"number": page_number, "text": _filled}


def _placement_forms(path):
    """The forms in the page's placementForms block, each {field: kind}. None when the block does not read or
    names a kind this rule cannot judge."""
    forms = _page_block(path, "placementForms")
    if not (isinstance(forms, list) and forms and all(
            isinstance(f, dict) and f and all(k in tuple(_PLACEMENT_KINDS) for k in f.values()) for f in forms)):
        return None
    return forms


def _added_after_cutoff(added, cutoff, unreadable=False) -> bool:
    """True when `added` is an ISO time after `cutoff`, and `unreadable` for a time that does not read. The
    stdlib parses it here, since a judged item write must not need the skills folder."""
    try:
        at = datetime.datetime.fromisoformat(str(added).replace("Z", "+00:00")).timestamp()
    except (ValueError, OverflowError, OSError):
        return unreadable
    return at > datetime.datetime.fromisoformat(cutoff).timestamp()


def _page_placement_forms():
    return _placement_forms(os.environ.get(ITEM_FIELDS_SEAM) or install_path(*ITEM_FIELDS_PAGE_PARTS))


def _not_placed(entry, needs) -> str:
    return "item %s: not placed, needs %s" % (str(entry.get("doc_id") or "?")[:80], needs)


def placed_edit_hit(entry) -> str:
    """The matched text when a str_replace puts blank text into a reason field. The stored reason is unseen, so the
    edit is judged by the text it puts in."""
    field = entry.get("field")
    if _filled(entry.get("new_str")) or not isinstance(field, str):
        return ""
    if not any(form.get(field) == "text" for form in _page_placement_forms() or []):
        return ""
    return _not_placed(entry, field)


def placed_hit(op, entry, data) -> str:
    """The matched text when this write leaves an open item unplaced, else "". A closed item and an arbiter ruling
    pass. A `set` is the whole item, so it fills one form, and so does a reopen (an `update` with status open and
    an `added` after PLACED_FROM, or one that does not read). Any other `update` is judged by the fields it
    carries, since the stored item is unseen: none is removed or blanked, and a new number carries its reason. A
    page with no readable block reads as unknown, and the write passes."""
    if op not in ("set", "update") or not isinstance(data, dict):
        return ""
    if data.get("status") == "closed" or data.get("arbiter") is True:
        return ""
    if op == "set" and data.get("added") not in (None, "") and not _added_after_cutoff(data["added"], PLACED_FROM):
        return ""
    new_item = op == "set" or (data.get("status") == "open" and "added" in data
                               and _added_after_cutoff(data["added"], PLACED_FROM, unreadable=True))
    forms = _page_placement_forms()
    if forms is None:
        return ""
    misses = []
    for form in forms:
        if not new_item and not any(field in data for field in form):
            return ""
        whole = new_item or any(kind == "number" and field in data for field, kind in form.items())
        miss = [field for field, kind in form.items()
                if (whole or field in data) and not _PLACEMENT_KINDS[kind](data.get(field))]
        if not miss:
            return ""
        misses.append(" and ".join(miss))
    return _not_placed(entry, ", or ".join(misses))


# ------------------------------------------------------------------ home: an open item's home names a roadmap step
#
# An answer goes back to the step its item's `home` names, so a new open decision or task whose home names no step has no receiver
# (decision questions-go-to-owner, "An answer goes to the step its item names"). On a repo with a roadmap (the record branch on origin holds steps) the home names a step
# (stale_pages.home_names_step, the one reader of the forms); on a repo with no roadmap it names a record: `decision <slug>`,
# `debt <slug>` or `todo <slug>`. Only an item `added` after HOME_CUTOFF is judged, so export_page.py --rebuild of old items passes.
# A write with no `added` is not judged (a set or an update that carries `home` with no `added`: the stored `added` is unseen; a known gap, note
# home-step-no-added-gap). An `added` that is present but unreadable is judged as new (home_judged).
# An update is judged only when it carries `home`. A closed item, an arbiter ruling and a str_replace pass. A roadmap
# that cannot be read is unknown: it passes, as past_rulings does.
HOME_RULE = "item-home-step"
HOME_CUTOFF = "2026-12-06T23:58:00Z"  # 17:58 CST Dec 6, the owner approving the plan: an item added after it must name a step; older items are never judged
HOME_REASON = ("A new open decision or task needs a `home` that names the roadmap step its answer feeds: `step <id>`, or the bare id of a step "
               "that exists. This home names none. File the step first, then write its id in `home`. Where the repo has no roadmap, "
               "name the record instead: `decision <slug>`, `debt <slug>` or `todo <slug>`. "
               "(decision questions-go-to-owner, a question's home is the step its answer feeds)")
_HOME_RECORD = re.compile(r"(?:decision|debt|todo)\s+\S+", re.IGNORECASE)  # the whole home, matched with fullmatch: `decision lease`, never `decision needed from owner`


def _instant(text):
    """The aware instant of an ISO time with `Z` or an offset, with or without seconds (no offset reads as UTC), else None."""
    try:
        at = datetime.datetime.fromisoformat(text.replace("Z", "+00:00")) if isinstance(text, str) else None
    except ValueError:
        return None
    return at if at is None or at.tzinfo else at.replace(tzinfo=datetime.timezone.utc)


def home_judged(added) -> bool:
    """True when an item `added` at this time is judged by the home rule: its instant is after HOME_CUTOFF, or it cannot be read (a bad stamp is
    judged as new, so it is no way past the rule). An instant is compared, never the text. Whether a write with no `added` at all is judged is the
    caller's choice. The one home of the cutoff test: stale_pages.py home-not-step calls it too."""
    at = _instant(added)
    return at is None or at > _instant(HOME_CUTOFF)


def home_step_hit(op, data, cwd="") -> str:
    """The matched text when this write of an open decision or task, added after HOME_CUTOFF, has a `home` that names no step of the
    checkout at `cwd` (a record on a repo with no roadmap), else "". An item whose `repo` is not the checkout's repo is not judged.
    Judged as the block above says. The one git read of the roadmap
    steps starts only after every cheaper test passes."""
    if op not in ("set", "update") or not _open_decision(data, ("decision", "task")) or data.get("arbiter") is True:
        return ""
    if data.get("added") is None or not home_judged(data["added"]) or (op == "update" and "home" not in data):
        return ""
    home = data.get("home")
    home = home if isinstance(home, str) else ""
    root = _git_root_of(cwd) if cwd else None
    if root is None or off_page_repo(data.get("repo"), _page_repo(root)):  # another repo's home names a step of that repo's roadmap
        return ""
    steps, state = _read_steps(root)
    if state == "ok":
        if _PAGE_SKILL_DIR not in sys.path:
            sys.path.append(_PAGE_SKILL_DIR)
        from stale_pages import home_names_step
        return "" if home_names_step(home, steps) else "home %r names no roadmap step" % home
    if state != "absent":
        return ""
    return "" if _HOME_RECORD.fullmatch(home.strip()) else "home %r names no step and no record" % home


# ------------------------------------------------------------------ the reasons, one table per surface

PAGE_REASONS = {STOPS_RULE: STOPS_REASON, PLACED_RULE: PLACED_REASON, HOME_RULE: HOME_REASON, "port-question": PORT_REASON, "uniform-pick": WIDENS_REASON, "press-link": PRESS_LINK_REASON,
                "command-in-item": COMMAND_REASON, "gh-login-switch": GH_LOGIN_REASON,
                "task-names-check": TASK_REASON, WHY_RULE: WHY_CITED_REASON, CROSS_REPO_RULE: CROSS_REPO_REASON,
                FORM_RULE: PAGE_FORM_REASON, STAKE_RULE: STAKE_REASON, "item-field-rendered": ITEM_FIELD_REASON,
                "item-field-page-only": PAGE_ONLY_REASON, "item-n-number": N_REASON,
                DEPARTS_RULE: PAGE_DEPARTS_REASON, PARK_RULE: PARK_REASON,
                "option-letter-keys": LETTER_KEYS_REASON, "rework-off-page": REWORK_REASON,
                LABELS_RULE: LABELS_REASON, FROZEN_RULE: FROZEN_REASON}
CHAT_STAKE_REASON = ("A question is the owner's only when he can judge it. Write the Problem line as "
                     "\"Problem (<stake>): <the problem, and why it needs his word>\", where stake is one of %s. "
                     "(decision owner-judge-test, a decision reaches the owner only when he can judge it)"
                     % ", ".join(OWNER_STAKES))
CHAT_REASONS = {"uniform-pick": CHAT_WIDENS_REASON, "press-link": CHAT_PRESS_LINK_REASON,
                FORM_RULE: CHAT_FORM_REASON, STAKE_RULE: CHAT_STAKE_REASON, DEPARTS_RULE: DEPARTS_REASON}


# ------------------------------------------------------------------ past rulings: the owner is never asked twice
#
# Decision question-form holds the ruling. `past_rulings` gathers what the owner already decided, so the one
# question judge (hooks/call_judge.py, and lint/report_guard.py for a relayed question) can refuse a question a
# standing record settles. Sources: docs/decisions and docs/debts (every record, one index line each), and the
# ruling sentences of the record branch's step notes (the 30 with the most word overlap). Three stores are searched
# like the records (one line each, ranked with them): docs/notes (one note per file), the `- ` items of docs/todo.md,
# and the `- ` bullets under `## Open gripes` of each ledger sheet that `item-stores.txt` lists. Of the records, only
# those that share a word with the question go in (a record the question names always does), a rare word counting
# more than a common one and the newer ruling first among equal scores. The whole block holds at most
# CANDIDATES_CAP characters, the lowest-ranked lines going first; the text the judge reads says how many were
# cut (see candidates_block). Closed page items are
# always unknown: a hook cannot call the Artifact tool, and the decision records carry their rulings.
# Cost: one git process, and one read of each note file, of todo.md, of `item-stores.txt` and of each sheet it lists,
# only when the caller already makes a model call; no file written.
PAST_RULING_RULE = "past-ruling"
CUT_NOTE = "%d more rulings that share words with the question, left out because the list is over its size limit"
UNVETTED_LINE = re.compile(r"^[ \t>*+-]*Unvetted:[ \t]*\S", re.I | re.M)
UNREADABLE = "unreadable"
CLOSED_ITEMS = "closed page items"
INDEX_CAP, STEP_TOP, RULED_TOP = 800, 30, 8
# The most characters of the candidate block (candidates_block). It bounds one model call, which must finish inside
# the question call's limit (call_judge.py call_timeout: the command-hook-timeout row less one full hang stop): the unfiltered block of about 475,000 characters timed out. It is no budget
# on the records: it cuts the lowest-ranked lines first, and the text the judge reads says how many records it left
# out (CUT_NOTE). Measured Nov 25, 2026 on the live docs tree, 9 questions of 27 to 552 characters: 190 to 552
# candidates, 79 to 102 shown, and the cap cut lines on all 9, so the cap binds on every question. The block ran
# 79,000 to 80,179 characters with the labelled questions, and one real call took 11.6 s (n=1).
CANDIDATES_CAP = 80000
RULING_EXTRA_CAP = 600  # the most a record's ruling section adds past INDEX_CAP, as sentences that state a ruling by the owner
RULING_HEADING = re.compile(r"^##[ \t]+The ruling[ \t]*$", re.I | re.M)
RULING_WORDS = re.compile(r"ruling|owner|shiv", re.I)
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
UNCHECKED_MARK = " (unchecked, not law)"  # the ruled store's mark on an entry no reader has checked: the one text of it
DATE_IN_TEXT = re.compile(r"\b20\d\d-\d\d-\d\d(?: \d\d:\d\d)?")
WORD = re.compile(r"[a-z]{3,}")
STOPWORDS = frozenset(("that", "this", "with", "from", "have", "will", "should", "would", "could", "there", "their",
                       "about", "which", "when", "what", "were", "been", "into", "than", "then", "them", "they",
                       "your", "also", "only", "does", "each", "more", "most", "must", "never", "other", "some",
                       "such", "same", "after", "before", "because", "owner", "ruling", "rulings",
                       "the", "and", "for", "may", "its", "are", "not", "can", "was", "has", "had", "but", "you",
                       "any", "all", "out", "who", "how", "why", "our", "did", "yet", "nor", "per", "via"))
# The folder part of a candidate id `<folder>/<slug>` (records, notes, todo items, ledger gripes): its slug words count.
RECORD_FOLDERS = ("decisions", "debts", "notes", "todo", "gripes")
CLAUDE_MD_FOLDER = "claude-md"  # the candidate ids of _claude_md_lines: `claude-md/rule-<id>`, `claude-md/grant-<name>`
ID_FOLDERS = RECORD_FOLDERS + (CLAUDE_MD_FOLDER,)
# An id a refusal may cite: `<folder>/<slug>` of an ID_FOLDERS folder.
RECORD_REF = re.compile(r"(?<![\w/-])(?:%s)/[\w.-]*\w" % "|".join(ID_FOLDERS))
# The folders whose records rank before a note, a todo item or a gripe line in _best_first.
RANKED_FIRST_FOLDERS = ("decisions", "debts")


def has_unvetted(text) -> bool:
    """True when the text carries an `Unvetted: <reason>` line: the question was sent knowingly unchecked."""
    return bool(UNVETTED_LINE.search(text or ""))


def _stem(word) -> str:
    """`word` with a plural ending dropped, so a singular and its plural count as one word: merges and merge, caps
    and cap, branches and branch, policies and policy."""
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith(("ches", "shes", "sses", "xes", "zes")):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word


def _words(text, plurals=False) -> set:
    """The words of `text` that can be shared: three letters or more, no stop word. With `plurals`, a plural is reduced
    to its singular (see _stem), so the two forms are one word; the step and ruled-store reads, and
    sendmessage_state's key words, keep each form as written."""
    found = set()
    for word in WORD.findall(str(text).lower()):
        stem = _stem(word) if plurals else word
        if word not in STOPWORDS and stem not in STOPWORDS:
            found.add(stem)
    return found


def _ruling_text(body) -> str:
    """The `## The ruling` section (to the next `## `), else the body after the title line, white space
    collapsed and cut at INDEX_CAP. A longer section also gets the sentences that
    state a ruling by the owner from past the cut (see _owner_sentences), so a ruling late in a long section still
    reaches the judge."""
    match = RULING_HEADING.search(body)
    if match:
        section = body[match.end():]
        nxt = re.search(r"^##[ \t]", section, re.M)
        section = section[:nxt.start()] if nxt else section
        text = " ".join(section.split())
        if text:
            extra = _owner_sentences(section)
            return text[:INDEX_CAP] + (" " + extra if extra else "")
    lines = body.splitlines()
    if lines and lines[0].startswith("#"):
        lines = lines[1:]
    return " ".join(" ".join(lines).split())[:INDEX_CAP]


def _units(section):
    """The sentences of `section`, white space collapsed, in order. A markdown table row (a line that starts with
    `|`) is one unit of its own, so a row that holds the ruling words is kept alone and not run on with its table.
    The units joined by one space are the section collapsed."""
    units, paragraph = [], []

    def flush():
        if paragraph:
            units.extend(SENTENCE_SPLIT.split(" ".join(" ".join(paragraph).split())))
            paragraph.clear()

    for line in section.splitlines():
        if line.lstrip().startswith("|"):
            flush()
            units.append(" ".join(line.split()))
        elif line.strip():
            paragraph.append(line)
    flush()
    return units


def _owner_sentences(section) -> str:
    """The units of `section` (see _units) that end past INDEX_CAP and carry a ruling word (RULING_WORDS), joined
    with a space, at most RULING_EXTRA_CAP characters in all, the space before them included. When they do not all
    fit, the one with the newest date comes first, then the rest in document order (a later ruling sits late
    in a long section); a unit that does not fit is skipped. The kept ones read in document order. "" when none."""
    found, pos = [], 0
    for unit in _units(section):
        end = pos + len(unit)
        pos = end + 1
        if end > INDEX_CAP and RULING_WORDS.search(unit):
            dates = DATE_IN_TEXT.findall(unit)
            found.append((len(found), max(dates) if dates else "", unit))
    picked, size = [], 1
    for index, _stamp, unit in sorted(found, key=lambda item: item[1], reverse=True):  # stable: ties keep order
        cost = len(unit) + bool(picked)
        if size + cost <= RULING_EXTRA_CAP:
            size += cost
            picked.append((index, unit))
    return " ".join(unit for _index, unit in sorted(picked))


def _record_index(root, folder, unknown, label, seen):
    """(folder exists, index lines `<folder>/<stem>: <ruling>`) for the records of root/docs/<folder>. A record
    or folder that cannot be read adds an unreadable source to `unknown`."""
    path = os.path.join(root, "docs", folder)
    if not os.path.isdir(path):
        return False, []
    lines = []
    try:
        names = sorted(n for n in os.listdir(path) if n.endswith(".md") and n.lower() != "readme.md"
                       and not (folder == "debts" and n.lower() == "notes.md"))  # the notes file holds no ruling
    except OSError as exc:
        unknown.append("%s (%s: %s)" % (label, UNREADABLE, type(exc).__name__))
        return True, lines
    for name in names:
        record_id = "%s/%s" % (folder, name[:-3])
        if record_id in seen:
            continue
        try:
            with open(os.path.join(path, name), encoding="utf-8") as handle:
                body = handle.read()
        except (OSError, UnicodeDecodeError):
            unknown.append("%s (%s: %s)" % (label, UNREADABLE, name))
            continue
        seen.add(record_id)
        lines.append("%s: %s" % (record_id, _ruling_text(body)))
    return True, lines


def _read_steps(root):
    """({step id: (note, why)}, state) from the step records of the record branch (lint/ruled_store.py step_records,
    the one reader). state is "ok", "absent" (no repo, no ref or no folder) or "unreadable: <why>" (git failed, odd
    answer, bad JSON). Never fetches."""
    if _git_root_of(root) is None:
        return {}, "absent"
    lint = os.path.join(HERE, "..", "lint")
    if lint not in sys.path:
        sys.path.append(lint)
    try:
        import ruled_store
    except Exception as exc:
        return {}, "%s: %s" % (UNREADABLE, type(exc).__name__)
    records, state, bad = ruled_store.step_records(root)
    if bad:
        return {}, UNREADABLE + ": bad JSON in " + bad[0]
    return {slug: (rec.get("note"), rec.get("why")) for slug, rec in records.items()}, state


# A step note's bookkeeping about who holds a step: it names no ruling.
BOOKKEEPING_PHRASE = re.compile(r"\b(?:lane:\s*|waiting\s+on\s+(?:the\s+)?)owner(?![\w-])", re.I)
SLUG_OR_PATH = re.compile(r"[\w.~/\\-]+")  # a token; it is a slug or a path when it holds "-", "/" or "\"
NOT_SLUGS = frozenset(("owner-typed", "owner-approved", "owner-ruled", "owner-picked"))
OWN_RULING_ID = re.compile(r"(?<![\w-])own-\w", re.I)  # an `own-` id, alone or in a file path: it cites a ruling


def _drop_slug_or_path(match) -> str:
    token = match.group()
    name = token.lstrip(".-").rstrip("./\\-")  # without the sentence's own punctuation
    if not set(name) & set("-/\\") or name.lower() in NOT_SLUGS or OWN_RULING_ID.search(name):
        return token
    return " "


def _ruling_test_text(sentence) -> str:
    """`sentence` as _step_rulings tests it for a ruling word: with no bookkeeping phrase, slug or path, since a
    word inside one names no ruling."""
    return SLUG_OR_PATH.sub(_drop_slug_or_path, BOOKKEEPING_PHRASE.sub(" ", sentence))


def _step_rulings(steps, words):
    """The top STEP_TOP ruling units of the step notes by word overlap with `words`, as `<step id>: <text>`
    lines. A unit is a sentence holding Ruling, owner or shiv (as _ruling_test_text reads it), plus the sentence
    after it (a ruling's detail often sits there). Overlap 0 never counts."""
    scored = []
    for step_id, fields in sorted(steps.items()):
        sentences = [s for f in fields if isinstance(f, str) for s in SENTENCE_SPLIT.split(f.strip()) if s]
        for i, sentence in enumerate(sentences):
            if not RULING_WORDS.search(_ruling_test_text(sentence)):
                continue
            tail = sentences[i + 1] if i + 1 < len(sentences) and not RULING_WORDS.search(sentences[i + 1]) else ""
            unit = (sentence + " " + tail).strip()
            overlap = len(_words(unit) & words)
            if overlap:
                scored.append((-overlap, len(scored), "%s: %s" % (step_id, unit)))
    return [line for _, _, line in sorted(scored)[:STEP_TOP]]


def _ruled_candidates(roots, unknown, words):
    """The open entries of the ruled store (lint/ruled_store.py, the one reader) whose ruling shares a word with the
    question (`words`, the step rulings' word test), as
    `ruled:<id>: <ruling> (owner <at>; open, not on main; supersedes <refs>)`, the most shared words first and the
    newest first among equal counts, at most RULED_TOP. An entry whose `scope.visibility` differs from the repo's
    (roots[0], read by lint/layout.py) is left out before the cap. An unchecked entry (supersedes_none starts with "unread") ends
    with " (unchecked, not law)". The store is read from the first root that has one: the repo, else the
    claude-settings checkout. No store anywhere adds "ruled store (absent)"; a store git failed to read adds
    "ruled store (unreadable: git)"."""
    lint = os.path.join(HERE, "..", "lint")
    if lint not in sys.path:
        sys.path.append(lint)
    try:
        import ruled_store
    except Exception as exc:
        unknown.append("ruled store (%s: %s)" % (UNREADABLE, type(exc).__name__))
        return []
    state = "absent"
    for root in roots:
        entries, state = ruled_store.read_store(root)
        if state == "ok":
            opened = [e for e in ruled_store.open_entries(entries, root) if ruled_store.in_scope(e, roots[0])]
            lines = []
            scored = [(len(_words(str(e.get("ruling", ""))) & words), e) for e in opened]
            newest = sorted((pair for pair in scored if pair[0]), key=lambda pair: ruled_store.entry_instant(pair[1]),
                            reverse=True)
            # The sort is stable: most shared words first, and the newest first among equal counts.
            for _count, entry in sorted(newest, key=lambda pair: -pair[0])[:RULED_TOP]:
                ruling = " ".join(str(entry.get("ruling", "")).split())[:INDEX_CAP]
                mark = UNCHECKED_MARK if ruled_store.is_unchecked(entry) else ""
                lines.append("ruled:%s: %s (owner %s; open, not on main; supersedes %s)%s"
                             % (entry.get("id", "?"), ruling, entry.get("at", "?"),
                                ruled_store.supersedes_text(entry), mark))
            return lines
        if state == "unreadable":
            break
    unknown.append("ruled store (%s)" % ("absent" if state == "absent" else "%s: git" % UNREADABLE))
    return []


SLUG_LEAD = re.compile(r"^([A-Za-z0-9][\w.-]{0,39}):[ \t]+(\S.*)$")


def _store_text(line) -> str:
    """`line` with white space collapsed and cut at INDEX_CAP."""
    return " ".join(line.split())[:INDEX_CAP]


def _store_path(root, kind, default, exists, label, unknown):
    """Where `root` keeps the store of layout kind `kind`: the first of lint/layout.py candidates (the repo's legacy-repos
    path, then the layout path) for which `exists` holds, so a repo that moved its store keeps being read. With none
    present, or a layout that cannot be read (that adds an unreadable `label` source to `unknown`), `default`, the fixed
    search_claims path."""
    try:
        layout = _layout()
        for found in layout.candidates(root, kind):
            if exists(os.path.join(root, *found.split("/"))):
                return found
    except ImportError:
        unknown.append("%s (%s: layout)" % (label, UNREADABLE))
    except (layout.LayoutError, KeyError) as exc:
        unknown.append("%s (%s: layout %s)" % (label, UNREADABLE, type(exc).__name__))
    return default


def _note_lines(root, unknown):
    """Candidate lines `notes/<slug>: <text>` for the files of root's notes store (layout kind `notes`; one note per
    file, `- <slug>: <text>`).
    An absent folder adds "notes (absent)"; a folder or file that cannot be read adds an unreadable source. An empty
    folder is no source failure."""
    search_claims = _claims()
    if search_claims is None:
        unknown.append("notes (%s: search_claims)" % UNREADABLE)
        return []
    path = os.path.join(root, *_store_path(root, "notes", search_claims.NOTES_STORE, os.path.isdir, "notes", unknown).split("/"))
    if not os.path.isdir(path):
        unknown.append("notes (absent)")
        return []
    try:
        names = sorted(n for n in os.listdir(path) if n.endswith(".md") and n.lower() != "readme.md")
    except OSError as exc:
        unknown.append("notes (%s: %s)" % (UNREADABLE, type(exc).__name__))
        return []
    lines = []
    for name in names:
        try:
            with open(os.path.join(path, name), encoding="utf-8") as handle:
                body = handle.read()
        except (OSError, UnicodeDecodeError):
            unknown.append("notes (%s: %s)" % (UNREADABLE, name))
            continue
        text = body.strip()
        text = text[2:] if text.startswith("- ") else text
        slug = name[:-3]
        if text.startswith(slug + ":"):
            text = text[len(slug) + 1:]
        if text.strip():
            lines.append("notes/%s: %s" % (slug, _store_text(text)))
    return lines


CLAUDE_MD_FILES = ("CLAUDE.md", ".claude/CLAUDE.md")
RULE_MARK = re.compile(r"<!--\s*rule:([\w-]+)\s*-->")
GRANT_CAP = 2500  # a Standing grants bullet is kept whole: its later clauses are the grant, so INDEX_CAP would cut them  # time-pinned-ok: only sets how much of a grant a person reads
GRANT_BULLET = re.compile(r"^- \*\*([^*]+)\*\*")


def _claude_md_lines(root, unknown):
    """Candidate lines `claude-md/<id>: <text>` from root's CLAUDE.md and .claude/CLAUDE.md: each rule sentence (the
    text before a `<!-- rule:<id> -->` marker, back to the last marker) as `claude-md/rule-<id>` (a prefix, so a rule id never equals a decision slug), and each bullet under
    `## Standing grants` (its bold name, then its lines to the next bullet) as `claude-md/grant-<name slug>`. So a
    question about a grant the file already gives is found. An absent file adds nothing; one that cannot be read adds an
    unreadable source."""
    lines = []
    for rel in CLAUDE_MD_FILES:
        path = os.path.join(root, *rel.split("/"))
        if not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                body = handle.read()
        except (OSError, UnicodeDecodeError):
            unknown.append("claude-md (%s: %s)" % (UNREADABLE, rel))
            continue
        start = 0
        for mark in RULE_MARK.finditer(body):
            text = body[start:mark.start()]
            start = mark.end()
            if text.strip():
                lines.append("claude-md/rule-%s: %s" % (mark.group(1), _store_text(text)))
        grants = re.search(r"^##[ \t]+Standing grants[ \t]*$(.*?)(?=^##[ \t]|\Z)", body, re.M | re.S)
        for bullet in re.split(r"^(?=- )", grants.group(1), flags=re.M) if grants else []:
            named = GRANT_BULLET.match(bullet)
            if named:
                slug = re.sub(r"[^a-z0-9]+", "-", named.group(1).lower()).strip("-")
                lines.append("claude-md/grant-%s: %s" % (slug, " ".join(bullet[2:].split())[:GRANT_CAP]))
    return lines


def _todo_lines(root, unknown):
    """Candidate lines `todo/<line number>: <text>` for each `- ` item of root's todo store (layout kind `todo`). No file adds
    "todo list (absent)"; one that cannot be read adds an unreadable source. An empty file is no source failure."""
    search_claims = _claims()
    if search_claims is None:
        unknown.append("todo list (%s: search_claims)" % UNREADABLE)
        return []
    path = os.path.join(root, *_store_path(root, "todo", search_claims.TODO_STORE, os.path.isfile, "todo list", unknown).split("/"))
    if not os.path.isfile(path):
        unknown.append("todo list (absent)")
        return []
    try:
        with open(path, encoding="utf-8") as handle:
            body = handle.read()
    except (OSError, UnicodeDecodeError):
        unknown.append("todo list (%s)" % UNREADABLE)
        return []
    return ["todo/%d: %s" % (number, _store_text(line[2:])) for number, line in enumerate(body.splitlines(), 1)
            if line.startswith("- ") and line[2:].strip()]


def _claims():
    """lint/search_claims.py (the one home of the item stores: their paths, the stores file reader and the gripe reader), or
    None when it cannot be imported."""
    lint = install_path("lint")
    if lint not in sys.path:
        sys.path.append(lint)
    try:
        import search_claims
    except ImportError:
        return None
    return search_claims


def _store_paths(unknown):
    """The paths of the user-level stores list (lint/search_claims.py user_store_paths, the one reader of the file, which
    bin/item-search reads too). No file adds "ledger gripes (absent)"; an unreadable file adds an unreadable source. A
    listed path that is missing is judged by the caller."""
    search_claims = _claims()
    if search_claims is None:
        unknown.append("ledger gripes (%s: search_claims)" % UNREADABLE)
        return []
    try:
        paths = search_claims.user_store_paths()
    except (OSError, ValueError):
        unknown.append("ledger gripes (%s: %s)" % (UNREADABLE, search_claims.USER_STORES_FILE))
        return []
    if paths is None:
        unknown.append("ledger gripes (absent)")
        return []
    return paths


def _gripe_lines(unknown):
    """Candidate lines `gripes/<id>: <text>` for each top-level bullet under the `## Open gripes` heading of each sheet
    that `item-stores.txt` lists (search_claims.gripe_bullets, the one reader of that section). A bullet that starts
    `<id>: ` gives that id, any other `gripes/line-<number>`. A listed sheet that is missing is absent; one that cannot
    be read adds an unreadable source; one with no such heading holds no gripe."""
    lines = []
    for sheet in _store_paths(unknown):
        if not os.path.isfile(sheet):
            unknown.append("ledger gripes (absent: %s)" % os.path.basename(sheet))
            continue
        try:
            with open(sheet, encoding="utf-8") as handle:
                body = handle.read()
        except (OSError, UnicodeDecodeError):
            unknown.append("ledger gripes (%s: %s)" % (UNREADABLE, os.path.basename(sheet)))
            continue
        rows, at = body.splitlines(), 0
        for first, _ in _claims().gripe_bullets(body):
            at = rows.index(first, at) + 1  # the bullet's own line number in the sheet, as the id of an id-less gripe
            number = at
            text = first[2:].strip()
            lead = SLUG_LEAD.match(text)
            lines.append("gripes/%s: %s" % (lead.group(1), _store_text(lead.group(2))) if lead
                         else "gripes/line-%d: %s" % (number, _store_text(text)))
    return lines


def _line_words(line) -> set:
    """The words a candidate line (`<id>: <text>`) can share with a question. A record's slug words count, as its id is
    its name. A ruled-store line's own `(owner <at>; ...)` tail is not its ruling and is left out."""
    ident, sep, text = line.partition(": ")
    if not sep:
        return _words(line, plurals=True)
    if ident.startswith("ruled:"):
        text = text.rsplit(" (owner ", 1)[0]
    elif "/" in ident and ident.split("/", 1)[0] in ID_FOLDERS:
        slug = ident.rsplit("/", 1)[-1]
        if not re.fullmatch(r"(?:line-)?\d+", slug):  # a todo or gripe numbered by its line says nothing in its id
            text += " " + slug.replace("-", " ")
    return _words(text, plurals=True)


def _word_weights(words, records) -> dict:
    """A weight for each word of `words`: the scorer of lint/search_claims.py (word_weights, its one home), over the words each
    record holds (see _line_words). Without that file every word weighs 1, and the unreadable store it leaves behind refuses
    the question (see unreadable_sources)."""
    claims = _claims()
    if claims is None:
        return dict.fromkeys(words, 1.0)
    return claims.word_weights(frozenset(words), records, _line_words)


def _line_score(line, weights) -> float:
    """The summed weight of the words of `weights` that a candidate line shares (lint/search_claims.py line_score)."""
    claims = _claims()
    if claims is None:
        return float(len(_line_words(line) & weights.keys()))
    return claims.line_score(line, weights, _line_words)


def _line_date(line) -> str:
    """The newest `YYYY-MM-DD[ HH:MM]` stamp in a candidate line, else "" (an undated line is the oldest)."""
    dates = DATE_IN_TEXT.findall(line)
    return max(dates) if dates else ""


def _records_to_send(lines, weights, named) -> list:
    """The record lines to send, in their own order: every record in `named`, and each other record that shares a word
    with the question (a key of `weights`). How many go in is decided by the size limit of the block alone (see
    candidates_block)."""
    return [line for line in lines if line.split(": ", 1)[0] in named or _line_score(line, weights) > 0]


def _best_first(lines, weights, named) -> list:
    """`lines` with the records in `named` first, then the open ruled-store entries (not yet on main, at most
    RULED_TOP), then the highest score first, then a decision or debt record before any other line, then the newest
    ruling first; the sort is stable, so lines equal in all keys keep the order the sources gave. candidates_block drops
    lines from the end, so the lowest-ranked go first."""
    out = sorted(lines, key=_line_date, reverse=True)
    out.sort(key=lambda line: not ("/" in line and line.split("/", 1)[0] in RANKED_FIRST_FOLDERS))
    out.sort(key=lambda line: -_line_score(line, weights))
    out.sort(key=lambda line: (line.split(": ", 1)[0] not in named, not line.startswith("ruled:")))
    return out


def past_rulings(question_text, repo_root):
    """(candidates, unknown). `candidates` are lines `<id>: <text>`, best first (see _best_first): the (up to eight)
    open ruled-store entries that share words with the question, as `ruled:<id>`; the decision and debt records the
    question names, then each record that shares a word with it (a record with no shared word is left out unless
    named), a rarer shared word scoring more and a newer ruling coming first among equal scores; the step rulings
    that share words with the question. `unknown` lists each source not
    searched: "<source> (absent)"
    for a source the repo does not have, "<source> (unreadable: ...)" for one that exists and failed, and always
    "closed page items". Absent sources never refuse; unreadable ones do (see unreadable_sources)."""
    candidates, records, unknown, seen = [], [], [], set()
    words = _words(question_text)
    roots = [repo_root]
    try:
        import guard_pointer  # the claude-settings checkout: the one home of the pointer line
        other = guard_pointer.pointer_checkout()
    except Exception:
        other = ""
    if not other:
        unknown.append("claude-settings decision records (absent)")
    elif os.path.realpath(other) != os.path.realpath(repo_root):
        roots.append(other)
    candidates += _ruled_candidates(roots, unknown, words)
    for folder, label in (("decisions", "decision records"), ("debts", "debt records")):
        found = False
        for root in roots if folder == "decisions" else roots[:1]:
            exists, lines = _record_index(root, folder, unknown, label, seen)
            found = found or exists
            records += lines
        if not found:
            unknown.append("%s (absent)" % label)
    records += _note_lines(repo_root, unknown) + _todo_lines(repo_root, unknown) + _gripe_lines(unknown)
    claude_md_ids = set()
    for root in roots:  # the pointer checkout's CLAUDE.md files too (its Standing grants reach every repo)
        for line in _claude_md_lines(root, unknown):
            if line.split(": ", 1)[0] not in claude_md_ids:
                claude_md_ids.add(line.split(": ", 1)[0])
                records.append(line)
    named = set(cited_rulings(question_text, [line.split(": ", 1)[0] for line in records]))
    weights = _word_weights(_words(question_text, plurals=True), records)
    candidates += _records_to_send(records, weights, named)
    steps, state = _read_steps(repo_root)
    if state == "ok":
        candidates += _step_rulings(steps, words)
    elif state == "absent":
        unknown.append("roadmap step notes (absent)")
    else:
        unknown.append("roadmap step notes (%s)" % state)
    unknown.append(CLOSED_ITEMS)
    return _best_first(candidates, weights, named), unknown


def unreadable_sources(unknown) -> list:
    """The unknown sources that exist and failed to read: they refuse as Unvetted. Absent ones and the closed page
    items never do."""
    return [u for u in unknown if "(%s" % UNREADABLE in u]


def unknown_line(unknown) -> str:
    """The one stderr line for the sources not searched."""
    return "past-ruling search unknown: " + ", ".join(unknown)


def candidate_ids(candidates) -> list:
    return [c.split(": ", 1)[0] for c in candidates]


def _past_text(candidates, unknown) -> str:
    text = "\n\nPast rulings (item 8), one per line as `<id>: <text>`:\n" + (
        "\n".join(candidates) if candidates else "(none found)")
    if unknown:
        text += ("\nNot searched: %s. A source not searched never means the question is clear."
                 % ", ".join(unknown))
    return text


def _fit(candidates, unknown):
    """(kept, unknown) for one model call. `candidates` come best first (past_rulings): while the text before the
    labelled questions is over CANDIDATES_CAP characters, the last line goes, so no line is cut. When lines went, the
    returned `unknown` also says how many, so the judge never reads a partial list as a whole one."""
    kept = list(candidates)
    said = list(unknown)
    while kept:
        said = list(unknown) + ([CUT_NOTE % (len(candidates) - len(kept))] if len(kept) < len(candidates) else [])
        if len(_past_text(kept, said)) <= CANDIDATES_CAP:
            return kept, said
        kept.pop()
    return kept, list(unknown) + ([CUT_NOTE % len(candidates)] if candidates else [])


def shown_candidates(candidates, unknown) -> list:
    """The candidate lines that candidates_block puts in the text the judge reads: the only ones it may cite."""
    return _fit(candidates, unknown)[0]


def candidates_block(candidates, unknown, questions=None) -> str:
    """The text added after the judge prompt's reply line: the candidate rulings that fit under CANDIDATES_CAP
    characters (see _fit), then the sources not searched and the count of rulings left out for size, then (with
    `questions`) the labelled questions of labels_block."""
    kept, said = _fit(candidates, unknown)
    return _past_text(kept, said) + (labels_block(questions) if questions else "")


def _plain_records(text) -> str:
    """`text` with `docs/decisions/<stem>.md` written as `decisions/<stem>` (a debt or a note likewise), the same record."""
    return re.sub(r"(?<=[\w-])\.md\b", "", re.sub(r"(?<![\w/-])docs/(?=(?:decisions|debts|notes)/)", "", text))


def _names_id(text, name) -> bool:
    """Whether `text` holds `name` as a whole token: not inside a longer word, path or slug."""
    return bool(re.search(r"(?<![\w/-])%s(?![\w/-])" % re.escape(name), text))


def _slugs(ruling_id) -> list:
    """The names a text may give `ruling_id`: the full id, and its slug (the part after the last "/" or after "ruled:")."""
    slug = ruling_id.rsplit("/", 1)[-1] if "/" in ruling_id else ruling_id.split("ruled:", 1)[-1]
    return [ruling_id] + ([slug] if slug != ruling_id else [])


def cited_rulings(text, ids) -> list:
    """The ids of `ids`, in order, that `text` names by the full id or by its slug."""
    text = _plain_records(text)
    return [i for i in ids if any(_names_id(text, name) for name in _slugs(i))]


_LIST_MARK = re.compile(r"^[ \t>]*(?:[-*+][ \t]+|\d{1,9}[.)][ \t]*)?")


def is_based_line(line) -> bool:
    """Whether `line` is a Based on label line, plain, quoted or listed."""
    return bool(BASED_LABEL.match(_LIST_MARK.sub("", line, count=1)))


# A question written in a reply's Input Needed item (decision question-form). The reply lists its lines with bullets, so
# each line's quote mark, bullet or number is taken off before the form's own patterns read it.
_NO_BULLET_MARK = re.compile(r"^[ \t>]*(?:\d{1,9}[.)][ \t]*)?")
_NO_NUMBER_MARK = re.compile(r"^[ \t>]*(?:[-*+][ \t]+)?")  # the quote mark and the bullet; a list number stays


# A reply may write each form label in bold: `**Goal:**`, `**Goal**:`, `**Problem (rule):**`, `**Problem (rule)**:`,
# `**Problem** (rule):`. The page draws only the plain labels, so the bold forms are read here, in the reply reader
# alone, and the shared patterns stay plain.
_BOLD_LABEL = re.compile(r"^\*\*(Goal|Problem|Based on|Departs from)((?:[ \t]*\([^()\n]*\))?)(?::\*\*|\*\*:)"
                         r"|^\*\*(Goal|Problem|Based on|Departs from)\*\*([ \t]*\([^()\n]*\)):", re.I)


def _plain_label(match) -> str:
    """The plain form of a bold form label that _BOLD_LABEL matched."""
    return "%s%s:" % (match.group(1) or match.group(3), match.group(2) or match.group(4) or "")


def reply_lines(section, keep_bullet=False, keep_number=False) -> str:
    """`section` with each line's leading quote mark, bullet or number taken off, and a bold form label made plain
    (Goal, Problem, Based on, Departs from): the text the form patterns read. With `keep_bullet` the bullet stays, so OPTION_KEY can tell a bulleted `a:` from
    a key. With `keep_number` a list number stays, for the reader of numbered options."""
    mark = _NO_NUMBER_MARK if keep_number else _NO_BULLET_MARK if keep_bullet else _LIST_MARK
    return "\n".join(_BOLD_LABEL.sub(_plain_label, mark.sub("", line, count=1), count=1)
                     for line in str(section).splitlines())


def offers_options(section) -> bool:
    """True when a reply's Input Needed item holds two or more option lines with distinct keys (OPTION_KEY). A bullet
    with a colon (`- a: 3 files`) is a list item, never a key."""
    keys = set()
    for line in reply_lines(section, keep_bullet=True).splitlines():
        match = OPTION_KEY.match(line)
        if match and not (match.group("bullet") and match.group("close") == ":"):
            keys.add(match.group("key").lower())
    return len(keys) >= 2


def reply_questions(section, keep_number=False) -> list:
    """The questions of a reply's Input Needed item, each as its own text, in order. A Goal line starts a new question
    when the one before it already holds a Goal line; an option line starts one when its digit prefix differs from the
    last option's (1a, 1b, then 2a; with a colon only `2a:` counts). Lines before the first start stay with the first question, so a single question is
    one text. Repeated plain keys (a, b, then a, b) start none: the key check refuses those. With `keep_number` each
    text keeps its list numbers; the questions split the same."""
    plain = reply_lines(section).splitlines()
    kept = reply_lines(section, keep_bullet=True).splitlines()
    shown = reply_lines(section, keep_number=True).splitlines() if keep_number else plain
    questions, now, digits, has_goal = [], [], "", False
    for text, line, out in zip(plain, kept, shown):
        match = OPTION_KEY.match(line)
        key = match.group("key").lower() if match and not (match.group("bullet") and match.group("close") == ":") else ""
        # A colon after a digit key starts a question only for `a` (`2a:`, the first option, like `2a)`). `2x: slow`
        # is an evidence line.
        prefix = "" if match and match.group("close") == ":" and not key.endswith("a") else re.match(r"\d*", key).group(0)
        goal = bool(GOAL_LINE.match(text))
        if now and ((goal and has_goal) or (prefix and digits and prefix != digits)):
            questions.append("\n".join(now))
            now, digits, has_goal = [], "", False
        now.append(out)
        has_goal = has_goal or goal
        digits = prefix or digits
    questions.append("\n".join(now))
    return questions


def reply_form_hit(section):
    """(rule, matched) for the first Goal, Problem or Based on line of a reply's Input Needed item that breaks the
    form (the lines the box and the page check), else ("", ""). Each question of the item (reply_questions) is judged
    on its own. The caller calls it for an item that offers a pick."""
    for ask in reply_records(section):
        hit = _first_hit(ask, REPLY_CHECKS)
        if hit[0]:
            return hit
    return PASS


# A `Based on (read)` or `Based on (measured)` line says the session read or measured the premise, so its source must
# be one this session read since its last compaction (decision question-form).
SOURCE_KINDS = ("read", "measured")


def source_lines(section) -> list:
    """[(kind, text)] of the `Based on (read)` and `Based on (measured)` lines of a reply's Input Needed item, in order."""
    return [(m.group(1).strip().lower(), m.group(2).strip()) for m in BASED_LINE.finditer(reply_lines(section))
            if m.group(1).strip().lower() in SOURCE_KINDS]


def based_source_hit(section, read_texts) -> str:
    """The miss when a `Based on (read)` or `(measured)` line of a reply's Input Needed item names no source, or names
    one that no text of `read_texts` holds, else "". A source is a token of swlshiv_precompaction.source_tokens (a path,
    a URL, a backticked command, a run id, a hash or a record slug). `read_texts` is that module's read_call_texts, or
    None when the transcript could not be read: then a named source reads unknown and passes, since a refusal needs a
    read that worked. A line that names no source is refused whatever the transcript says."""
    import swlshiv_precompaction
    for kind, rest in source_lines(section):
        line = "Based on (%s): %s" % (kind, rest if len(rest) <= 100 else rest[:100].rstrip() + "...")
        tokens = swlshiv_precompaction.source_tokens(rest)
        if not tokens:
            return "%r names no source: a path, a command in backticks, a run id or a URL" % line
        if read_texts is not None and not any(t in text for text in read_texts for t in tokens):
            return "%r names a source this session has not read since its last compaction (%s)" % (
                line, cut_list.joined(tokens, 3))
    return ""


def named_rulings(text, ids) -> list:
    """The ids of `ids`, in order and once, that a `Based on (ruling):` line of `text` names by id or slug. The one
    code reader of the allow in PAST_RULING_ITEM; a Based on line of another kind and a mention elsewhere name none.
    A line may sit in a quote or a list."""
    lines = "\n".join(_LIST_MARK.sub("", line, count=1) for line in text.splitlines())
    body = "\n".join(m.group(2) for m in BASED_LINE.finditer(lines) if m.group(1).strip().lower() == "ruling")
    return cited_rulings(body, ids)


def _listed_ruling(candidates, ruling_id) -> str:
    """The text of the listed line of `ruling_id` after its id, else ""."""
    prefix = ruling_id + ": "
    return next((c[len(prefix):] for c in candidates if c.startswith(prefix)), "")


TIME_UNKNOWN = "time unknown"
_OWNER_DATE = re.compile(r"\b(?:owner|ruling)\b[^.;\n]{0,40}?(%s)" % DATE_IN_TEXT.pattern, re.I)
_RULED_OWNER_DATE = re.compile(r"\(owner[ ,]+(%s)" % DATE_IN_TEXT.pattern)


def ruling_time(candidates, ruling_id) -> str:
    """The date of the cited ruling itself, from its listed line: the one beside its owner marker, else the line's first
    date (a later date in the line is a later edit, never the ruling's time). "time unknown" when the line has none. A
    ruled-store line ends in `(owner <at>; ...)`, which is read before any word of the ruling's own text."""
    body = _listed_ruling(candidates, ruling_id)
    if ruling_id.startswith("ruled:"):
        found = _RULED_OWNER_DATE.findall(body)
        if found:
            return found[-1]
    owned = _OWNER_DATE.search(body)
    if owned:
        return owned.group(1)
    first = DATE_IN_TEXT.search(body)
    return first.group(0) if first else TIME_UNKNOWN


DECIDES_MAX = 240  # the most characters of the one sentence that says what a ruling decides
_MARKER_LEAD = re.compile(r"((?:[^:\n]|(?<=\d):(?=\d)){1,120}):\s+")
_QUOTES = "\"“”"
_DECIDES_END = re.compile(r"(?<=[.!?])[%s]?\s+" % _QUOTES)


def ruling_decides(candidates, ruling_id) -> str:
    """What the cited ruling decides: the first sentence of its listed line after its marker ("Owner, <date>, page item
    9:"), read by code from the record, never from the judge's reason. The sentence ends at its first sentence end, or at
    the close of a quote that opens it, whichever comes first; it is cut at DECIDES_MAX. "" when the line has none."""
    body = _listed_ruling(candidates, ruling_id).strip()
    if body.endswith(UNCHECKED_MARK):
        body = body[:-len(UNCHECKED_MARK)]
    if ruling_id.startswith("ruled:"):
        body = body.rsplit(" (owner ", 1)[0]  # the store's own metadata tail
    lead = _MARKER_LEAD.match(body)
    if lead and re.search(r"\b(?:owner|ruling)\b", lead.group(1), re.I):
        body = body[lead.end():]
    body = body.strip()
    if body and body[0] in _QUOTES:
        closing = re.search("[%s]" % _QUOTES, body[1:])
        if closing:
            body = body[1:closing.start() + 1]
    sentence = _DECIDES_END.split(body.strip(" " + _QUOTES), 1)[0].strip(" " + _QUOTES)
    if len(sentence) > DECIDES_MAX:
        sentence = sentence[:DECIDES_MAX].rsplit(" ", 1)[0].rstrip(" ,;:") + "..."
    return sentence


def split_questions(text, starts) -> list:
    """`text` cut into one piece per question. `starts` are the line numbers (from 0) where a question sits; a line of
    a Based on label (plain, quoted or listed) never starts one. A piece runs to the next question's line, so its own
    Based on lines stay with it. Text before the first question belongs to no question, so a Based on line there passes
    nothing. `[text]` when no line starts a question."""
    lines = text.splitlines()
    starts = sorted(i for i in set(starts) if 0 <= i < len(lines) and not is_based_line(lines[i]))
    if not starts:
        return [text]
    bounds = starts + [len(lines)]
    return ["\n".join(lines[a:b]) for a, b in zip(bounds, bounds[1:])]


# ------------------------------------------------------------------ the question units: one cut, labelled by code
#
# Both paths cut the asked text into question units once (split_questions, or a box's own questions) and call these
# functions with the units. Code gives each unit its label Q1, Q2, ... in the text the judge reads (labels_block), and the
# judge's answer lists the labels a listed ruling covers (`questions`). The judge never counts. The answer can only narrow
# which units are refused: a unit passes only when its own Based on (ruling) line names the cited ruling.

_QUESTION_LEAD = re.compile(r"^[\s>*_`-]*(?:input needed[\s*_:]*)?", re.I)
_LABEL_NAME = re.compile(r"Q(\d{1,4})", re.I)
QUESTION_WORDS = 8  # how many first words name a question in a refusal
LABEL_WORDS = 24  # how many first words tell a unit apart in the judge's labelled list


def unit_label(number) -> str:
    """The label code gives the `number`th unit (from 1)."""
    return "Q%d" % number


def _first_words(question, limit, first_line=True) -> str:
    """The first `limit` words of `question` (its first non-blank line, or all its lines; a Based on line is no part of it),
    with "..." when cut."""
    lines = [line for line in question.splitlines() if _QUESTION_LEAD.sub("", line).strip() and not is_based_line(line)]
    text = (lines[0] if first_line else " ".join(lines)) if lines else ""
    words = _QUESTION_LEAD.sub("", text).split()
    return " ".join(words[:limit]) + ("..." if len(words) > limit else "")


def labels_block(questions) -> str:
    """The text added after the judge's reply line: each question unit under its label, one line each, so the judge
    answers with the labels code gave and never counts the questions itself."""
    lines = ["%s: %s" % (unit_label(n), _first_words(q, LABEL_WORDS, first_line=False)) for n, q in enumerate(questions, 1)]
    return ("\n\nThe code cut the text above into %d question%s and labelled them, one per line as `<label>: <its first "
            "words>`:\n%s" % (len(lines), "" if len(lines) == 1 else "s", "\n".join(lines)))


def _listed_units(listed, count):
    """The unit numbers (from 1) that the judge's list of labels names, in order, or None when the list is missing, empty,
    not a list, or holds a label that names no unit: the caller then judges every unit."""
    if not isinstance(listed, list) or not listed:
        return None
    numbers = []
    for label in listed:
        match = _LABEL_NAME.fullmatch(label.strip()) if isinstance(label, str) else None
        if not match or not 1 <= int(match.group(1)) <= count:
            return None
        numbers.append(int(match.group(1)))
    return numbers


_BASED_RULING_MENTION = re.compile(r"^[ \t>*_`+-]*(?:\d{1,9}[.)])?[ \t*_`]*based on[^\n]{0,6}ruling", re.I | re.M)
BASED_LINE_HINT = ('A Based on (ruling) line is read only when it sits on its own line under its question, starting '
                   '"Based on (ruling):".')
# The refusal for an item-8 answer that names no listed ruling. Code-written: none of the judge's words go in it.
NO_RULING_NAMED_TEXT = ("A past ruling may cover this question, but the check named none of the listed rulings. Read the listed "
                        "rulings: if one decides this question, add a `Based on (ruling): <id>` line that names it and send the "
                        "question again. If none does, send the question again as it is.")


def _based_line_unattached(units, context) -> bool:
    """True when `context` holds more Based on (ruling) lines than the units read as their own (a bold label, a line
    before the first question): the code could not attach one."""
    seen = len(_BASED_RULING_MENTION.findall(context))
    read = sum(1 for unit in units for m in BASED_LINE.finditer("\n".join(_LIST_MARK.sub("", ln, count=1)
                                                                     for ln in unit.splitlines()))
               if m.group(1).strip().lower() == "ruling")
    return seen > read


def past_ruling_text(reason, ids, candidates, questions, listed=None, context=None) -> str:
    """The refusal text of a past-ruling verdict, or "" when no question is refused. `reason` is the judge's answer, read
    only for the listed ids it cites; `ids` the listed ids, `candidates` the listed lines, `questions` the text of each
    question unit with its own Based on lines (unit n is labelled Q<n>). `listed` is the judge's list of labels of the
    units a cited ruling covers. A unit passes only when each cited ruling is named in its own Based on (ruling) line,
    so a line in one unit never passes its neighbour, and nothing the judge answers passes a unit that names none. A
    list narrows which units are refused: a listed unit is judged and an unlisted one never is. With no list, or a list
    with a label that names no unit, every unit that names no cited ruling is refused and the text says "one of the
    questions". The text names the one unit it refuses by label and first words ("this question" when there is one unit).
    `context` is the whole text the units were cut from (default: the units): when it holds a Based on (ruling) line that
    no unit read, the text adds BASED_LINE_HINT. The one home of the text for both paths: the id, its time and one
    sentence of what it decides, both read from the listed line, and the remedy line to add. None of the judge's words
    reach it."""
    cited = cited_rulings(reason, ids)
    questions = list(questions) or [""]
    unnamed = [[i for i in cited if i not in named_rulings(q, ids)] for q in questions]
    numbers = _listed_units(listed, len(questions))
    judged = range(len(questions)) if numbers is None else sorted({n - 1 for n in numbers})
    refused = [k for k in judged if unnamed[k]]
    if not refused:
        return ""
    if len(questions) == 1:
        target = "this question"
    elif numbers is None or len(refused) > 1:
        target = "one of the questions"
    else:
        target = '%s ("%s")' % (unit_label(refused[0] + 1), _first_words(questions[refused[0]], QUESTION_WORDS))
    ruling_id = unnamed[refused[0]][0]
    when = "%s (%s)" % (ruling_id, ruling_time(candidates, ruling_id))
    text = "%s may decide %s; it may be stale." % (when, target)
    decides = ruling_decides(candidates, ruling_id)
    if decides:  # quoted, and with no colon before it: a ruling that opens with a verb is a fact here, never an order
        text += ' The ruling reads "%s"%s' % (decides, UNCHECKED_MARK if _listed_ruling(candidates, ruling_id).endswith(UNCHECKED_MARK) else "")
    text += (" A question that names the ruling passes. Its line reads: Based on (ruling): %s, may be stale: "
             "<why it may be stale>" % when)
    if _based_line_unattached(questions, "\n".join(questions) if context is None else context):
        text += ". " + BASED_LINE_HINT
    return text


def ruling_cite(reason, ids, strict=False) -> str:
    """Classify a refusal reason against the ids the model was shown. "bogus" when the reason opens with a
    `decisions/..` or `debts/..` record that was not shown. With `strict` (a call that judges item 8 alone), also
    "bogus" when it names such a record anywhere, or names no shown id. "cited" when it names a shown id and is not
    bogus. "" for any other refusal (a form item): without `strict`, an unshown id named mid-reason stays one."""
    reason = _plain_records(reason)
    shown = cited_rulings(reason, ids)
    opening = RECORD_REF.match(reason.lstrip(" \t\n*_`'\"([>"))
    if opening and opening.group(0) not in ids:
        return "bogus"
    if strict and [r for r in RECORD_REF.findall(reason) if r not in ids]:
        return "bogus"
    if shown:
        return "cited"
    return "bogus" if strict else ""


def _all_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _all_strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _all_strings(v)


def chat_units(tool_input, sources=False) -> list:
    """(marker text, words text) for each question of a box with 2+ options: the question text that may carry the
    Unvetted line, and every string of the question, one per line (a `Based on` line starts its own line), for the
    word overlap and the named-ruling read. A loss source is cut, since a cited path's words are no part of the
    question; `sources` keeps it, for the search-claim check."""
    questions = tool_input.get("questions") if isinstance(tool_input, dict) else None
    units = []
    for q in questions if isinstance(questions, list) else []:
        options = q.get("options") if isinstance(q, dict) else None
        if isinstance(options, list) and len([o for o in options if isinstance(o, dict)]) >= 2:
            shown = q if sources else _unsourced_question(q)
            units.append((str(q.get("question") or ""), "\n".join(_all_strings(shown))))
    return units


def page_units(judged) -> list:
    """(marker text, words text) for each write of `judged_item_writes`, a task too (every question is vetted).
    The marker text is the item's `context`, or a str_replace's new_str."""
    units = []
    for write in judged:
        data = write.get("data")
        if "new_str" in write:
            units.append((write["new_str"], write["new_str"]))
        elif isinstance(data, dict):
            shown = dict(data, options=_unsourced_options(data["options"])) if "options" in data else data
            units.append((str(data.get("context") or ""), "\n".join(_all_strings(shown))))
    return units


# ------------------------------------------------------------------ the consult before an ask (rule consult-before-ask)
#
# A question with two or more options reaches the owner only after a refuter run or a send to the consultant read it
# (decision plan-refuter). The evidence is read from the session's transcript by hooks/guard_search_claim.py consult_gap; this
# home holds what the question itself says: the refuter run it cites, the reason it is the owner's alone, and its option labels.
CONSULT_EXEMPT_REASONS = ("meaning", "test")  # his meaning, or a test only he can run; a grant is no reason
# `Owner-only: <reason word>` inside a labelled line, as the whole declaration: a reason with more words after it is free text.
OWNER_ONLY_LINE = re.compile(r"\bOwner-only:[ \t]*(\w+)[ \t]*(?=[).;,\n]|$)", re.I | re.M)
REFUTER_CITE = re.compile(r"\bRefuter:[ \t]*([\w-]+)", re.I)  # `Refuter: <agent id>`; the id must be a finished run (consult_gap)
_TAG_AFTER_KEY = re.compile(r"^([ \t>]*(?:[-*+][ \t]+)?(?:\*\*|\()?\d*[A-Za-z])[ \t]*\((?:my pick|recommended|pick)\)", re.I)
_PICK_TAG = re.compile(r"\((?:my pick|recommended|pick)\)", re.I)  # the writer's lean, no part of an option's name
_NUMBERED_OPTION = re.compile(r"^[ \t>]*(?:[-*+][ \t]+)?\d{1,2}[.)][ \t]+(\S.*)$")
_LABEL_END = re.compile(r"\s+(?:—|--?)\s+|\bGain:|[;.](?:\s|$)")  # where an option line stops being its label


def owner_only_reason(text) -> str:
    """The listed reason (CONSULT_EXEMPT_REASONS) a question declares with `Owner-only: <reason>`, lower case, else ''."""
    for found in OWNER_ONLY_LINE.finditer(str(text)):
        if found.group(1).lower() in CONSULT_EXEMPT_REASONS:
            return found.group(1).lower()
    return ""


def refuter_cites(text) -> set:
    """The agent ids a question cites with `Refuter: <agent id>`."""
    return {found.group(1) for found in REFUTER_CITE.finditer(str(text))}


# The line a question carries when it goes out over a refuter's `revise`, so a clash on money, a rule or an act that cannot
# be undone reaches him with the objection stated. No line lifts `refuted`, a weak or missing option: a known weak option
# never reaches him (decision plan-refuter, "A question gets a refuter").
OBJECTION_LINE = re.compile(r"\bRefuter objects:[ \t]*\S", re.I)
_PROBLEM_TEXT = re.compile(r"^[ \t>]*(?:[-*+][ \t]+)?(?:\*\*)?Problem[ \t]*\([^)\n]*\)(?:\*\*)?:(?:\*\*)?[ \t]*(.+)$", re.I | re.M)
CONSULT_FROM = "2026-12-31T00:00:00-06:00"  # a set of an item added before this needs no refuter, so a restore of old items passes


def problem_sentence(text) -> str:
    """The sentence of the question's Problem line, folded, without the `Refuter:` cite that is added after the read; ''
    for a text with no Problem line."""
    found = _PROBLEM_TEXT.search(str(text))
    if not found:
        return ""
    sentence = re.split(r"\(?\s*\bRefuter(?: objects)?:", found.group(1), flags=re.I)[0]
    return " ".join(sentence.split()).strip(" .;,").casefold()


def read_by(brief, text) -> bool:
    """True when `brief`, a refuter run's, holds the Problem sentence of the question `text`, white space and case apart: the run
    read this card, not another one with the same option words. A question with no Problem line has no sentence to look for
    and is True: the form check refuses that one."""
    return problem_sentence(text) in " ".join(str(brief).split()).casefold()


def _option_labels(options) -> list:
    return [o.label.strip() for o in _page_options(options) or ()]


def _stored_card(root, doc_id):
    """The item `doc_id` as origin's record branch holds it (waiting/items/<id>.json), else None: no repo, no ref, no such
    item, or a read that failed. One git start, never a fetch."""
    if root is None or not re.fullmatch(r"[\w.-]+", str(doc_id)):
        return None
    lint = os.path.join(HERE, "..", "lint")
    if lint not in sys.path:
        sys.path.append(lint)
    try:
        import ruled_store
        refs, _ = ruled_store.record_refs(root)
        code, out = ruled_store._git(root, ["show", "%s:waiting/items/%s.json" % (refs[0], doc_id)]) if refs else (None, b"")
        found = json.loads(out.decode("utf-8")) if code == 0 else None
    except Exception:
        return None
    return found if isinstance(found, dict) else None


def _same_card(stored, context, labels) -> bool:
    """True when a write leaves the card he reads as `stored` has it: the same option labels, and the same Problem sentence
    or no `context` at all."""
    return (_option_labels(stored.get("options")) == labels
            and (not context or problem_sentence(context) == problem_sentence(stored.get("context") or "")))


NO_CONTEXT = "item %s changes options and sends no `context`: send the context with them"


def page_consult_units(judged, cwd="") -> list:
    """(context, option labels) for each write of `judged_item_writes` that shows him a new pick of two or more options. A task
    is steps, not a pick. A write that leaves the card as origin's record branch holds it (_same_card: a restore, or options
    sent again with a design or a recommendation) shows nothing new. A `set` of an item added before CONSULT_FROM is a
    restore too."""
    units, root = [], None
    for write in judged:
        data = write.get("data")
        if not isinstance(data, dict) or data.get("kind") == "task" or data.get("steps"):
            continue
        if write.get("op") == "set" and data.get("added") not in (None, "") \
                and not _added_after_cutoff(data["added"], CONSULT_FROM, unreadable=True):
            continue
        ask = page_record(write.get("op"), data)
        labels = [o.label.strip() for o in ask.options or ()]
        if len(labels) < 2:
            continue
        context = ask.text or ""
        root = root or (_git_root_of(cwd) if cwd else None)
        stored = _stored_card(root, write.get("doc_id"))
        if stored is not None and _same_card(stored, context, labels):
            continue
        # options with no context show no card a run could have read: no label backs it, so it is refused
        units.append((context, [label for label in labels if label]) if context else (NO_CONTEXT % write.get("doc_id"), []))
    return units


def _option_label(text) -> str:
    """The label of an option line: its text up to the dash, `Gain:` or sentence end that starts its effects, without a
    (Recommended) tag."""
    cut = _LABEL_END.search(text)
    return _PICK_TAG.sub("", text[:cut.start()] if cut else text).strip(" \t.,;:*")


def consult_units(tool_input) -> list:
    """(question text, option labels) for each question of a box with 2+ options."""
    units = []
    for ask in box_records(tool_input):
        labels = [RECOMMENDED.sub("", o.label).strip() for o in ask.options]
        units.append((ask.text, [label for label in labels if label]))
    return units


def reply_option_texts(section) -> list:
    """The option labels of a reply's Input Needed question: the text after each option key (OPTION_KEY, with a `(my pick)`
    tag allowed after the key), else after each numbered item, up to the dash or `Gain:` that opens its effects."""
    plain = reply_lines(section, keep_bullet=True).splitlines()
    lettered = []
    for line in plain:
        line = _TAG_AFTER_KEY.sub(r"\1", line)
        found = OPTION_KEY.match(line)
        if found and not (found.group("bullet") and found.group("close") == ":"):
            lettered.append(_option_label(line[found.end() - 1:]))
    if len(lettered) >= 2:
        return [label for label in lettered if label]
    numbered = [_NUMBERED_OPTION.match(line) for line in str(section).splitlines()]  # reply_lines drops the number
    return [label for label in (_option_label(m.group(1)) for m in numbered if m) if label]


_PHRASE_OPEN = re.compile(r"(?:^|[:,;(\"'/-]\s*|[?.]\s+|\b(?:or|and|vs|either)\s+)$")  # what may stand before a label that is set off
_PHRASE_CLOSE = re.compile(r"^(?:$|\s*[,;.:)(\"'/?!-]|\s+(?:or|and|vs)\b)")  # what may stand after it


def _without_option_key(line) -> str:
    """`line` without the option key it starts with (`a) `, `(a) `, `a. `, `1. `: OPTION_KEY and _NUMBERED_OPTION, the one reader
    of a key), else `line`. The key is no word of the label, and what follows it starts the label."""
    line = _TAG_AFTER_KEY.sub(r"\1", line)
    found = OPTION_KEY.match(line)
    if found and not (found.group("bullet") and found.group("close") == ":"):
        return line[found.end() - 1:]
    numbered = _NUMBERED_OPTION.match(line)
    return numbered.group(1) if numbered else line


def folded_in(text, label) -> bool:
    """True when the folded `label` stands in the folded `text` as a phrase: whole words, set off before and after by the
    text's start or end, a mark (`: , ; ( " ' / -`, or `?` or `.` and a space, before, `, ; . : ) ( " ' / ? ! -` after, each line's end counting as one) or
    `or`, `and`, `vs`; an option key (`a)`, `1.`) at a line start is no part of the line, or of the label. A keyed label also
    stands as written, for a list inside one line. The one comparison of an option against a brief: `Yes` is not found in
    `the yes path`, nor `No` in `no rollback`, nor `No` in `know`."""
    wants = {_fold(label), _fold(_without_option_key(str(label)))} - {""}
    flat = " ; ".join(_fold(_without_option_key(line)) for line in str(text).splitlines() if line.strip())
    for want in wants:
        for found in re.finditer(r"(?<!\w)%s(?!\w)" % re.escape(want), flat):
            if _PHRASE_OPEN.search(flat[:found.start()]) and _PHRASE_CLOSE.search(flat[found.end():]):
                return True
    return False


# ------------------------------------------------------------------ option keys: one letter, one question

# The key of an option line: `a)`, `(a)`, `a.`, `a:`, `**a**`, `**a)**`, with a bullet and a digit prefix (`1a`)
# allowed. The line must go on with text, so a sentence that opens with a one-letter word is no key. A bullet with
# a colon (`- a: 3 files`) is a list item, never a key.
OPTION_KEY = re.compile(r"^[ \t]*(?P<bullet>[-*+][ \t]+)?(?:\*\*|\()?(?P<key>\d*[A-Za-z])(?P<close>\)|\.|:|\*\*)"
                        r"(?:\*\*)?[ \t]+\S", re.M)


def _option_keys(reply) -> list:
    """(key, question line, option text) for each option line of the reply's Input Needed item. The question line
    is the last non-option line with a `?` before the option, else the item's first line. The option text is the
    line after its key. Both are lowercased with spaces folded."""
    lint = install_path("lint")
    if lint not in sys.path:
        sys.path.append(lint)
    from report_guard import input_needed_section  # the one reader of the Input Needed item
    found, asked, first = [], "", ""
    for line in input_needed_section(reply).splitlines():
        match = OPTION_KEY.match(line)
        if match and not (match.group("bullet") and match.group("close") == ":"):
            option = " ".join(line[match.end() - 1:].lower().split())
            found.append((match.group("key").lower(), asked or first, option))
            continue
        plain = " ".join(line.lower().split())
        if plain:
            first = first or plain
            asked = plain if "?" in plain else asked
    return found


def _same_question(one, other) -> bool:
    """True when two (question line, option text) pairs are one question sent again: the option texts are equal,
    and the question lines, reworded or not, share at least half of their words (lowercase words of 4+ letters,
    minus the stop words). Lines with no such word compare as text."""
    (one_q, one_option), (other_q, other_option) = one, other
    if one_option != other_option:
        return False
    a, b = _words(one_q), _words(other_q)
    return one_q == other_q or (bool(a | b) and len(a & b) * 2 >= len(a | b))


def key_overlap(reply, earlier_replies) -> str:
    """The option keys, comma joined, that two questions share. A key used twice in the Input Needed of `reply` is
    a clash. So is a key that an assistant reply since the last human message also uses under a different question
    line or option text. The same key, option text and question, reworded or not, is a question sent again, never a
    clash. '' when none clash."""
    seen, clash = {}, set()
    for key, question, option in _option_keys(reply):
        if key in seen:
            clash.add(key)
        seen.setdefault(key, (question, option))
    for earlier in earlier_replies:
        for key, question, option in _option_keys(earlier):
            if key in seen and not _same_question(seen[key], (question, option)):
                clash.add(key)
    return ", ".join(sorted(clash))
