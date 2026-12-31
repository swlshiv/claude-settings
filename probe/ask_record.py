"""Throwaway prototype: one Ask record for the chat box, a waiting-page write and a reply's Input Needed item, and the
form checks of hooks/question_form.py run over it. Not wired into any hook."""
import os
import sys
from dataclasses import dataclass

sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "hooks"))
import question_form as q  # noqa: E402

PASS = q.PASS


@dataclass
class Option:
    name: str          # how a miss names it
    how: str
    gain: str
    lose: str
    source: object
    has_gain: bool
    has_lose: bool


@dataclass
class Ask:
    surface: str       # box | page | reply
    op: str            # box | reply | set | update | str_replace
    kind: object       # decision | task | note | None (not carried)
    closed: bool
    carried: frozenset  # the fields this write names; box and reply carry all they have
    text: str          # the form text, kept whole: box question, reply question, page context
    options: object    # [Option], or None when not carried
    old: str = ""      # str_replace only
    new: str = ""
    field: str = ""
    added: object = None
    raw: object = None    # the surface's own data: page item data, or the box question
    entry: object = None  # the page write itself


# ------------------------------------------------------------------ adapters

def from_box(question):
    """An Ask, or None for a question that asks no choice."""
    options = question.get("options") if isinstance(question, dict) else None
    options = [o for o in options if isinstance(o, dict)] if isinstance(options, list) else []
    if len(options) < 2:
        return None
    found = []
    for i, o in enumerate(options, 1):
        desc = q._option_text(o, "description")
        cut, source = q._split_source(desc)
        prose = q.CHAT_URL.sub("", cut)
        effects = list(q.EFFECT_TEXT.finditer(prose))
        parts = {e.group(0)[:4].lower(): e.group(0).split(":", 1)[1] for e in effects}
        found.append(Option("'%s'" % (q._option_text(o, "label") or i), prose[:effects[0].start()] if effects else prose,
                            parts.get("gain", ""), parts.get("lose", ""), source,
                            bool(q.GAIN_TEXT.search(desc)), bool(q.LOSE_TEXT.search(desc))))
    return Ask("box", "box", "decision", False, frozenset(("context", "options")), str(question.get("question") or ""),
               found, raw=question)


def from_page(op, entry, cwd=""):
    data = q._write_data(entry, cwd)
    if op == "str_replace":
        return Ask("page", op, None, False, frozenset(), "", None, old=str(entry.get("old_str") or ""),
                   new=str(entry.get("new_str") or ""), field=entry.get("field"), raw=data, entry=entry)
    if not isinstance(data, dict):
        return Ask("page", op, None, False, frozenset(), "", None, raw=data, entry=entry)
    options = data.get("options")
    found = None
    if isinstance(options, list):
        found = [Option(str(i), o.get("how"), o.get("gain"), o.get("lose"), o.get("source"),
                        q._filled(o.get("gain")), q._filled(o.get("lose")))
                 for i, o in enumerate(options, 1) if isinstance(o, dict)]
    return Ask("page", op, data.get("kind"), data.get("status") == "closed", frozenset(data),
               str(data.get("context") or ""), found, added=data.get("added"), raw=data, entry=entry)


def from_reply(section):
    """One Ask per question of the item."""
    return [Ask("reply", "reply", "decision", False, frozenset(("context",)), text, None)
            for text in q.reply_questions(section)]


# ------------------------------------------------------------------ the one form check

def _old_item(ask, cutoff):
    """A page set added before a rule's cutoff, which that rule does not judge."""
    return (ask.op == "set" and ask.added not in (None, "")
            and not q._added_after_cutoff(ask.added, cutoff))


def _carries(ask, field):
    return ask.op != "update" or field in ask.carried


def framing(ask):
    """full (all form checks), loose (loss source and one-sentence only) or none: decision_form_hit's gate."""
    if ask.surface != "page":
        return "full"
    if not isinstance(ask.raw, dict) or ask.closed:
        return "none"
    if ask.op == "set":
        return "full" if ask.kind in (None, "decision") else "none"
    if ask.kind is None:
        if q.WHY_YOURS_LINE.search(ask.text) or not q.GOAL_LINE.search(ask.text):
            return "loose"
        return "full"
    return "full" if ask.kind == "decision" else "none"


def c_lines(a):
    return q._lines_hit(a.text) if _carries(a, "context") else PASS


def c_effects(a):
    if a.options is None:
        return PASS
    return q._effects_hit([(o.name, o.has_gain, o.has_lose) for o in a.options])


def c_source(a):
    if a.options is None or _old_item(a, q.SOURCE_FROM):
        return PASS
    for i, o in enumerate(a.options, 1):
        if not q.names_loss_source(o.source):
            if a.surface == "box":
                return q.FORM_RULE, "option %s names no source for its loss: add `Source:` after `Lose:`" % o.name
            return q.FORM_RULE, "option %d names no source for its loss in `source`" % i
    return PASS


def c_departs(a):
    if not _carries(a, "context"):
        return PASS
    miss = q.departs_hit(a.text)
    return (q.DEPARTS_RULE, miss) if miss else PASS


def c_recommend(a):
    if a.surface == "box":
        question = a.raw
        options = [o for o in question["options"] if isinstance(o, dict)]
        miss = q.chat_recommendation_miss(question, options)
    elif a.surface == "page":
        miss = q.recommendation_miss(a.op, a.raw)
    else:
        return PASS
    return (q.FORM_RULE, miss) if miss else PASS


def c_waiting(a):
    if a.surface == "page" and _carries(a, "context") and not q.waiting_filled(a.text):
        return q.FORM_RULE, "no Waiting on line, or one with no text after the colon"
    return PASS


def c_sentence(a):
    if a.surface == "reply" or _old_item(a, q.SENTENCE_FROM):
        return PASS
    # a kindless update outside the frame has its options and why judged, never its context
    miss = q._line_sentence_miss(a.text) if _carries(a, "context") and framing(a) == "full" else ""
    if not miss and a.options is not None:
        miss = q._effects_sentence_miss([("option %d's %s" % (i, f), getattr(o, f))
                                         for i, o in enumerate(a.options, 1) for f in ("how", "gain", "lose")])
    if not miss and a.surface == "page" and _carries(a, "why") and isinstance(a.raw.get("why"), str):
        miss = q._sentence_miss("why", a.raw["why"])
    if not miss and a.surface == "box":
        for line in a.text.split("\n"):
            if line.strip() and not q.LABELLED_LINE.match(line) and not q._told_by_another_check(line):
                miss = "a line with no form label (the box has no Details): %s" % line.strip()[:60]
                break
    return (q.FORM_RULE, miss) if miss else PASS


def c_pointer(a):
    if a.surface == "box":
        miss = q.pointer_miss(q._all_strings(q._unsourced_question(a.raw)))
        return (q.FORM_RULE, miss) if miss else PASS
    if a.surface == "page":
        miss = q.page_pointer_hit(a.op, a.raw)
        return (q.FORM_RULE, miss) if miss else PASS
    return PASS


# One list of checks. ORDER is what differs between the surfaces on main.
CHECKS = {"lines": c_lines, "effects": c_effects, "source": c_source, "departs": c_departs,
          "recommend": c_recommend, "waiting": c_waiting, "sentence": c_sentence, "pointer": c_pointer}
CANONICAL = ("lines", "effects", "source", "departs", "recommend", "waiting", "sentence", "pointer")
AS_MAIN = {"box": ("lines", "effects", "departs", "source", "sentence", "pointer", "recommend"),
           "page": CANONICAL, "reply": ("lines",)}
APPLIES = {"box": ("lines", "effects", "source", "departs", "recommend", "sentence", "pointer"),
           "page": CANONICAL, "reply": ("lines",)}


def form_hit(ask, order_mode, applies=None):
    order = CANONICAL if order_mode == "canonical" else AS_MAIN[ask.surface]
    applies = applies or APPLIES[ask.surface]
    frame = framing(ask)
    for name in order:
        if name not in applies:
            continue
        if name != "pointer":  # page_pointer_hit has its own gate
            if frame == "none" or (frame == "loose" and name not in ("source", "sentence")):
                continue
        hit = CHECKS[name](ask)
        if hit[0]:
            return hit
    return PASS


# ------------------------------------------------------------------ the three entry points over the record

def box_hit(tool_input, order_mode="canonical"):
    questions = tool_input.get("questions") if isinstance(tool_input, dict) else None
    for question in questions if isinstance(questions, list) else []:
        ask = from_box(question)
        if ask is None:
            continue
        options = [o for o in question["options"] if isinstance(o, dict)]
        # The two box-only guards are inline in q._chat_question_hit, so they are copied here.
        for o in options:
            label, desc = q._option_text(o, "label"), q._option_text(o, "description")
            if q.RECOMMENDED.search(label) and q.WIDENS_MARK.search(label + " " + desc):
                return "uniform-pick", "recommended option goes against the uniform ruling"
        for o in options:
            label, desc = q._option_text(o, "label"), q._split_source(q._option_text(o, "description"))[0]
            links = [{"label": u, "url": u} for u in q.CHAT_URL.findall(desc)]
            text, press_text = q._owner_press_text(label, q.EFFECT_TEXT.sub("", desc))
            if not q._press_field_ok(text, links, press_text=press_text):
                return "press-link", "option presses in a web app with no url to the page"
        hit = form_hit(ask, order_mode)
        if hit[0]:
            return hit
    return PASS


def page_hit(op, entry, cwd="", session_id=None, order_mode="canonical"):
    """q.item_hit's sequence, with decision_form_hit and page_pointer_hit replaced by form_hit."""
    ask = from_page(op, entry, cwd)
    data = ask.raw
    for check in (q.item_field_hit, q.item_n_hit):
        hit = check(op, entry, data)
        if hit:
            return "item-field-rendered", hit
    if ask.op == "str_replace":
        if ask.field in q.CROSS_REPO_FIELDS:
            return q.CROSS_REPO_RULE, q.CROSS_REPO_EDIT_REASON
        hit = q.placed_edit_hit(entry)
        if hit:
            return q.PLACED_RULE, hit
        hit = q.task_str_replace_hit(entry)
        if hit[0]:
            return hit
        if ask.field == "command":
            hit = q.gh_edit_hit(ask.old, entry.get("new_str"))
            if hit:
                return "gh-login-switch", hit
        hit = q.form_str_replace_hit({"field": ask.field, "old_str": ask.old, "new_str": ask.new})
        if hit[0]:
            return hit
        if q._judged_fragment(ask.field):
            hit = q.pointer_miss([entry.get("new_str") or ""])
            if hit:
                return q.FORM_RULE, hit
        for rule, check in (("option-letter-keys", q.key_named_hit), ("rework-off-page", q.reworked_hit)):
            hit = check([ask.new])
            if hit:
                return rule, hit
        return PASS
    page_repo = q._page_repo(cwd)
    for rule, check in ((q.STOPS_RULE, lambda: q.stops_hit(op, data)),
                        (q.PLACED_RULE, lambda: q.placed_hit(op, entry, data)),
                        (q.HOME_RULE, lambda: q.home_step_hit(op, data, cwd)),
                        ("port-question", lambda: q.port_item_hit(op, data)),
                        (q.CROSS_REPO_RULE, lambda: q.cross_repo_hit(op, data, page_repo, session_id) if page_repo else None),
                        ("uniform-pick", lambda: q.widens_pick_hit(data)),
                        ("press-link", lambda: q.press_link_hit(op, data)),
                        ("command-in-item", lambda: q.command_in_item_hit(data)),
                        ("gh-login-switch", lambda: q.gh_login_hit(data))):
        hit = check()
        if hit:
            return rule, hit
    hit = q.task_check_hit(op, data)
    if hit[0]:
        return hit
    hit = form_hit(ask, order_mode)
    if hit[0]:
        return hit
    for rule, check in (("option-letter-keys", lambda: q.option_letter_hit(op, data)),
                        (q.FROZEN_RULE, lambda: q.frozen_letters_hit(op, data)),
                        ("rework-off-page", lambda: q.rework_off_page_hit(data))):
        hit = check()
        if hit:
            return rule, hit
    return PASS


def reply_hit(section, order_mode="canonical", applies=None):
    for ask in from_reply(section):
        hit = form_hit(ask, order_mode, applies)
        if hit[0]:
            return hit
    return PASS
