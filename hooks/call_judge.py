#!/usr/bin/env python3
"""PreToolUse judge for an Agent spawn, an AskUserQuestion call and an ArtifactData write of a
waiting-page item. One command hook replaces the settings.json `prompt` hook on Agent and the `agent`
hook on AskUserQuestion. A prompt hook sees only the call's JSON. An agent hook reads files with tools and
returns ok. Neither has a command field, so neither runs guard_core.refuse, the one home of the owner
override (decision owner-override).

An Agent spawn gets a model call only when it is an Explore spawn whose model field is haiku, or is missing on a brief with no
`Audit:` first-line marker (spawn_judged), or its
brief names the page (names_page, which adds PAGE_ITEM_CLAUSE to the prompt); every other spawn passes with no
call (owner, 23:58 CST Dec 12, 2026; decision haiku-prompt-hooks).

A privacy limit (decision public-paths-no-scrub, hooks/privacy_stance.py, the rule's one home): a brief whose sentences may
set one (`limits`) is judged for it, whatever its role, and a Workflow call whose script, script file or args may set
one gets a call of its own, on the spawn row. A judged box or item write that uses a privacy word carries the clause in its
one call. A finding refuses under the decision's slug, and an override lifts it. Cost: one model call for such a brief or
script, none for any other; no new call for a question; one read of the script file for a Workflow call that names one.

An AskUserQuestion box runs hooks/question_form.py chat_hit first. A hit refuses with the rule it
names, through the same refuse(), and makes no model call; the model sees only a box that passes.
Each call that passes gets one model verdict through decision_watch.invoke_model, the one model caller.
A verdict {"ok": false, "reason": R} refuses through guard_core.refuse(), the one home of the override
check, the override line and the guard.log line. The rules are `spawn-judge` and `question-judge`.

An ArtifactData call exits first unless its action is set, update, str_replace or batch, before any heavy import.
A call with no write on collection `items` exits before importing question_form.
For the rest, question_form.page_item_hit picks the item writes of this repo's waiting page. A write
that item_hit refuses gets no model call: guard.py refuses it. The writes that pass and carry options,
context or steps (question_form.judged_item_writes) go into one prompt, so the call makes one model call, however
many writes a batch holds. A write that is a re-ask (new `options` plus a `lastAnswer` note with no picked choice) adds NONE_DIRECTION_RULE
to that one prompt, once. A set or update with non-empty `options` adds WIDENING_RULE once: an option that widens what a
shared tool accepts must carry `widens: true`, and the judge refuses an unmarked one by its option key (decision
uniform-over-variants). WIDENING_RULE is built from question_form.WIDENS_KEY on each read (module `__getattr__`, no cache), so an
Agent spawn or a non-item ArtifactData call never imports question_form for it. No other write changes the prompt. The page and the chat box share the eight judge
items, so both places get the same review. A task item (kind task, or any write that carries `steps`) that carries context, steps or
options is judged too, on the same eight items and one task rule in PAGE_PROMPT: a step that replaces text
quotes the whole line or value and shows the line after the change in full. A str_replace on `context`
that passes item_hit is judged on its new_str alone, as a fragment: the prompt tells the model to judge
only plain words, unexplained ids and pointers outside the item, and never to flag a missing line or
option. The ArtifactData str_replace field is one top-level string key, so only `context` occurs in
practice (note page-judge-dead-fragment-fields). Before that call, a written pick of two or more options
(question_form.page_consult_units) is refused as consult-before-ask with no model call when no refuter run of the
session read its card (guard_search_claim.consult_refusal, decision plan-refuter).

Model guard (only an override the owner typed lifts it, and a grant of another rule does not): an Explore spawn whose model field is neither sonnet nor opus, except a missing one on
an `Audit:` brief, which the guard fills. That is the Explore row of agent-model-cap. Any override lifts every other
refusal.

A question (a box with 2+ options, a page decision) also gets item 8, the past-ruling check: question_form.past_rulings
adds the decision, debt and step rulings to the same one model call. The check always runs; a task gets it too. When it cannot
run (a model error, a source that exists and cannot be read, or a refusal that cites a record the model was not
shown), the question is refused with the Unvetted remedy, unless its own text carries an `Unvetted:` line. An absent
source allows, with one stderr line.

A judged page write with non-empty `options` adds YES_NO_CLAUSE. When the model answers `yes_no: true`, the hook prints
YES_NO_HINT as additionalContext, once per call, on an allow (the past-ruling pass included). On the question-judge refusal
of the model's own answer it prints YES_NO_REFUSAL_HINT instead, in the refusal's one JSON output (the deny, or the lift
line when an override lifts it). The reply-miss and bogus-cite refusals carry none. Neither text refuses or changes a
refusal's reason, and an AskUserQuestion box never gets either (decision question-form). Cost: no new process, file or
model call.

A page reply (question_form.reply_item_writes: an update or str_replace of `reply` on a page item, closed or not, or on an ask;
a set writes a whole document, such as a restore, and its reply is not judged) is judged beside
the owner's words, an item's `lastAnswer` or an ask's `text`, for proportion (decision page-reply-in-proportion, rule `page-reply-in-proportion`). The rule text is
read at judge time from output-styles/shiv-stylisms.md (reply_rule), never copied here. A reply-only call runs on
Sonnet, reads no past ruling and starts no git process. A call that also judges a question folds the replies into that
one prompt, and a refusal marked `reply` names the reply rule. A missing file or anchor allows, with one stderr line
that names it. Cost: one model call per hook run, and one read of the style file for a reply write; none for others.

A session never writes an ask's `text`, and a hook cannot read the page's database, so the words are read from the last
read of that ask in the writer's transcript (ask_words). A transcript that holds no such read refuses the write, with no
model call, and says to read each such ask. No readable transcript allows it, with one stderr line. Cost: one backwards read
of the transcript for each ask reply, as far as that read, and the whole file when there is none. An agent's own transcript
is read first, then the main one.

Fail open. Any other model error, odd answer or unreadable input allows, with one stderr line.

The plain asks (decision owner-override) are the owner's own words, so a model error, a timeout or an odd answer never
grants anything, with one stderr line. model_ask() reads the owner's choice of one model of MODEL_FAMILIES (decision
agent-model-cap, the owner's model name), Opus and Fable included: there is no keyword form for any of them. It tells a no
from an error, because override.grant_model_ask keeps a held model on a no and ends it on an error. override.grant_model_ask
calls it, from the prompt hook hooks/local_time.py, only for an owner prompt that names a model. Cost: one model call (the
local_time row's model and effort, OPUS_ASK_TIMEOUT s), none for any other prompt. override_ask() reads the owner's present ask to override a refusal and
fails CLOSED through _ask_judge, which holds the one call. override.grant_override_ask calls it only for an owner prompt that
carries the whole word `override` outside code spans, has no whole word `opus`, and passes the gates. Cost: one such model
call, none for any other.
Its companion opus_scope() only narrows: for a plain ask that model_ask said yes to for Opus or Fable, that names no role,
and that has earlier owner prompts, it names the roles those prompts name. It fails OPEN to every role (None) with one
stderr line, because the rule is "scope from context, fall back to every role" (decision owner-override).
Cost: one more model call (the local_time row's model and effort, OPUS_SCOPE_TIMEOUT s) for such an ask, none for any other.
"""
import collections
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.realpath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

# The audit marker comes from shared_names, the home guard.py also imports it from (rule
# building-allow-list-is-the-constant). Cost: importing guard.py for it measured about 120 ms per Agent spawn;
# shared_names is standard library only and adds about 2 ms.
import privacy_stance  # noqa: E402  stdlib only: the one home of the privacy check (decision public-paths-no-scrub)
import shared_names  # noqa: E402
from shared_names import EXPLORE_AUDIT_MARKER  # noqa: E402
from shared_names import DATA_TOOL, MODEL_FAMILIES  # noqa: E402  stdlib only: the one home of the tool name and the model list

OK_SHAPE = {"ok": (True, False)}
SPAWN_RULE, QUESTION_RULE = "spawn-judge", "question-judge"
# The record each refusal cites. The spawn judge has its own; every other rule here (the model's question verdict
# and the code rules question_form.chat_hit names) is the question reviewer's.
SPAWN_CITE = "(decision haiku-prompt-hooks, the spawn judge refuses an audit Explore on haiku and a brief that orders a page item)"
QUESTION_CITE = "(decision question-reviewer-agent-hook, a question is reviewed before it reaches the owner)"
PRIVACY_CITE = "(decision public-paths-no-scrub, only secrets are private)"
REPLY_RULE = "page-reply-in-proportion"
REPLY_CITE = "(decision page-reply-in-proportion, a reply on the page is in proportion to the owner's comment)"
# The anchors of output-styles/shiv-stylisms.md the reply judge reads. Without REPLY_ANCHOR no reply is judged; a
# neighbour that is missing is named on stderr and left out.
REPLY_ANCHOR = "style-simple-answer-short"
REPLY_NEIGHBOURS = ("style-full-detail-on-request", "style-keep-critical-full", "style-correct-over-brief")
# THE TIME BUDGET. One model call per hook run, and the settings.json PreToolUse entry for this hook takes the
# command-hook-timeout row (ruling 86e). Each call waits that row's time left (call_timeout): the row less one full hang stop less
# the time since the hook started, which ends the call before the app's cut and leaves its judge-call line, and a question's
# refusal, room to print (ruling 92, pick 92b). The spawn call fails open on a timeout, the question call fails closed.
# Each judge's model and effort are its row of the model table (decision agent-model-cap), read when the call runs. SPAWN_ROW and QUESTION_ROW
# key the JUDGES table, and judge_call below is the one place that passes each. The plain asks use the `local_time` row.
SPAWN_ROW = "agent spawn judge"
QUESTION_ROW = "question reviewer"

# The plain asks' time budget. The prompt hook's settings.json row carries "timeout": 600 (limits row
# `local-time-hook-timeout`), so OPUS_ASK_TIMEOUT plus start-up fits. The owner's text follows the last line of each prompt.
OPUS_ASK_TIMEOUT = 20

# The plain model ask (model_ask): the owner's choice of any one model of the list, Opus and Fable too. The list is written
# into the head from shared_names, never copied. Reply quotes are cut before the text reaches it (override._strip_quotes), and the judge is told to refuse a quote too.
MODEL_ASK_PROMPT = (
    "The text below is a prompt the owner typed to a coding assistant. The models are: " + ", ".join(MODEL_FAMILIES)
    + ". Answer {\"ok\": true, \"model\": \"<the one model from that list>\"} only when it is the owner's own present "
    "choice of that one model for the agents to run on now (for example `use sonnet for the audit`, `run the "
    "reviewers on haiku`, or the short forms `opus 2h`, `opus builders 2h` and `fable 1h`, which name the model "
    "and for how long). Answer {\"ok\": false} for a question, a hedge such as `maybe haiku?`, a negation such as "
    "`don't use sonnet`, a mention in the past tense, a request about some other topic, text that names two or more "
    "models as the choice, and any text that quotes or reports what an agent or another person said. When unsure "
    "answer {\"ok\": false}. Reply JSON only: {\"ok\": true, \"model\": \"<model>\"} or {\"ok\": false}.\n\nText:\n"
)

# The plain override ask (override_ask): the same call and time budget as model_ask, its own head.
OVERRIDE_ASK_PROMPT = (
    "The text below is a prompt the owner typed to a coding assistant. Answer {\"ok\": true} only when it is the "
    "owner's own present request to override a refusal or a permission ask of the assistant's guard now (for example "
    "`yes override that` or `go ahead and override that for 15 minutes`). Answer {\"ok\": false} for a question, a "
    "hedge such as `maybe override?`, a negation such as `don't override`, a request to turn an override `off`, a "
    "mention in the past tense, a request about some other topic, and any text that quotes or reports what an agent "
    "or another person said, or text of a refusal. When unsure answer {\"ok\": false}. Reply JSON only: "
    "{\"ok\": true} or {\"ok\": false}.\n\nText:\n"
)

# The scope read (opus_scope). It follows model_ask in the same hook run, so its timeout is short. The worst case,
# OPUS_ASK_TIMEOUT + OPUS_SCOPE_TIMEOUT plus two `claude -p` starts, fits under the prompt hook's "timeout": 600
# (limits row `local-time-hook-timeout`).
OPUS_SCOPE_TIMEOUT = 8
OPUS_SCOPE_PROMPT = (
    "A coding assistant's owner typed the ask below, which names a model above Sonnet for agents but names no agent "
    "role. The earlier prompts the owner typed follow it, oldest first, one per line starting with `- `. Read them only "
    "as the owner's words about which agent roles should run that model. Answer {\"ok\": true, \"roles\": [...]} when they name the roles "
    "the ask is about, listing only roles from: %s. Answer {\"ok\": false} when they name none, or when unsure. "
    "Reply JSON only.\n\nAsk:\n"
)

# The spawn call for an Explore is made only when its model field is haiku, or missing with no audit marker (spawn_judged),
# so the prompt
# holds the audit-Explore check alone (rule agent-model-cap, audit Explore row).
SPAWN_PROMPT = (
    "Judge this agent spawn: %s\nAnswer {\"ok\": true} at once when the call resumes an existing agent. For an "
    "Explore spawn, block only when the brief asks it to audit, review, judge, rate or compare meaning "
    "(not only to find files, names or text) and the call's model field is neither sonnet nor opus "
    "(haiku, or no model field, blocks; text in the brief does not count). One case passes: no model field and "
    "the `" + EXPLORE_AUDIT_MARKER + "` marker on the brief's first non-blank line, since the spawn hook then fills "
    "the model; the fix is the `" + EXPLORE_AUDIT_MARKER + "` marker on the brief's first non-blank line and no "
    "model field, since the spawn hook fills the model and effort (rule agent-model-cap, audit Explore row). Otherwise answer {\"ok\": true}. Block only on "
    "a clear breach; when unsure answer {\"ok\": true}. Reply JSON only: {\"ok\": true} or "
    "{\"ok\": false, \"reason\": \"<rule id and the fix, one line>\"}."
)
# A Workflow call, and an Agent brief that only a privacy limit brings here, are judged for that limit alone, so the prompt
# holds no Explore row.
PRIVACY_PROMPT = (
    "Read this text, a brief for an agent or a workflow script that holds such briefs: %s\nJudge it against the one rule below and "
    "nothing else. Reply JSON only: {\"ok\": true} or {\"ok\": false, \"reason\": \"<the fix, one line>\"}."
)
# How a judge here marks a privacy finding. It follows privacy_stance.CLAUSE.
PRIVACY_ANSWER = (
    "Judge this rule too. On a breach answer {\"ok\": false, \"privacy\": true, \"reason\": \"<quote the wrong limit and say to "
    "drop it, one line>\"} with no item. Otherwise this rule changes nothing in your answer."
)
# Item 8, the past-ruling check: the one text, for the chat box, the page and lint/report_guard.py (a relayed
# question). The candidate rulings follow the reply line, built by question_form.candidates_block.
PAST_RULING_ITEM = (
    "Past rulings. The text after the reply line lists past rulings, one per line as `<id>: <text>`. Refuse when "
    "the question asks the owner to decide what a listed ruling already decides, or when its premise is "
    "something a standing decision already explains (such as asking what a rule means when a decision says why "
    "it was set so). A question whose `Based on (ruling): ...` line names that ruling (its id or slug) passes: "
    "a re-ask the ruling allows is fine. This item passes when no list follows. "
    "When you refuse, the reason names the listed id, such as decisions/<name>, and gives the ruling's date. "
    "The code labels the questions Q1, Q2, ... in the list that follows the rulings. When you refuse, the answer "
    "also carries \"item\": 8, and \"questions\": the labels of every question the ruling covers, such as [\"Q2\"]. "
    "Never count the questions yourself."
)
# The question-judge call of lint/report_guard.py (a Stop whose reply asks the owner something; its own row). It waits the hook's
# time left (limits.judge_seconds_left, called there).
# The seven items, then the eighth, a question to the owner is judged on: one text, for the chat box and the page.
JUDGE_ITEMS = (
    "1. The Goal is in the owner's terms.\n"
    "2. The Problem is one plain sentence that says why it needs his word.\n"
    "3. Each premise is in plain words. When the question rests on how things behave, one premise gives a count of real "
    "cases. A str_replace fragment and a task are never flagged for a missing count.\n"
    "4. Each option's gain and lose are plain effects on the owner, not on a record.\n"
    "5. No unexplained ids: explain every decision id, branch, sha, key or rule name in plain words.\n"
    "6. Nothing points outside the box, such as an earlier message or an item number.\n"
    "7. One option is recommended, and each option could be the pick: none is filler or a straw man.\n"
    "8. " + PAST_RULING_ITEM + "\n"
    "Reply JSON only: {\"ok\": true} or {\"ok\": false, \"item\": <the number of the item that misses, 1 to 8>, "
    "\"reason\": \"<the item that misses, and the fix, one line>\"}. For item 8 also add \"questions\", as that item says."
)
QUESTION_PROMPT = (
    "Review this AskUserQuestion call: %s\nAnswer {\"ok\": true} at once for a question with one option "
    "or none. Otherwise judge the question box alone. Code has already checked the form lines and the "
    "marks on each option, so judge only these. Block only on a clear miss; when unsure answer "
    "{\"ok\": true}.\n" + JUDGE_ITEMS
)
# A page write carries only the fields it changes, so the prompt names the fields and judges only those.
PAGE_PROMPT = (
    "Review these writes of a waiting-page item, each as {op, doc_id, data}: %s\nThe item is a question to "
    "the owner. Its `context` holds the Goal, Problem and Based on lines. Each entry of `options` has a "
    "label, a `gain` and a `lose`. `recommended` (old name `pick`) is the recommendation. Code has already checked the form lines "
    "and the marks on each option, so judge only the items below, and only the fields a write carries: a "
    "write with no `options` is not flagged for options, one with no `context` is not flagged for the "
    "Goal, Problem or premises, and one with no `recommended` or `pick` is not flagged for item 7, because the stored item "
    "is unseen. A write with op str_replace carries only `field` and `new_str`, a fragment of that field. "
    "Judge a fragment only for plain words, unexplained ids, and pointers outside the item (items 3 to 6), "
    "and never flag a missing line or option, because the rest of the item is unseen. A task item has "
    "`context` (the Why yours line) and `steps` (the text the owner reads and follows), and may carry "
    "options. Judge a task's `steps` and `context` on the items below, and on one more rule: a step that "
    "tells the owner to replace text quotes the whole unit it replaces, the whole line or the whole value, "
    "and shows the line after the change in full. A step that names only the changed part, such as "
    "\"find X and change it to Y\", misses that rule, because the owner then drops the rest of the line. "
    "That rule reaches a task's `steps` and `context` on a set or update; a str_replace reaches only the "
    "top-level string field `context`, never `steps`. A task item is judged only on plain words, "
    "unexplained ids, pointers outside the item, that whole-unit rule and item 8, and never on the Goal, "
    "the Problem or a recommended option, because a task has none of them. "
    "Block only on a clear miss; when unsure answer {\"ok\": true}.\n" + JUDGE_ITEMS
)
# The reply check's text. The rule itself is read at judge time (reply_rule) into the first `%s`; the second holds the
# reply writes. The answer line differs: a call that also judges a question marks which check missed.
REPLY_PROMPT = (
    "Judge each page reply to the owner against this rule:\n%s\n"
    "The replies, each as {op, doc_id, data}: %s\n`data.reply` is what the page sends him. `data.lastAnswer` is his "
    "latest comment on that item: `note`, and `messages` when he sent several, so read them all. `ask` is the question "
    "he typed himself, which the reply answers. A `choice` with no "
    "note is a plain pick with no comment. An entry with no `lastAnswer` and no `ask` has a comment you cannot see (a str_replace "
    "also carries only a fragment of the reply, in `new_str`): never refuse it for its length or detail. Block only "
    "on a clear miss; when unsure answer {\"ok\": true}.\n"
)
REPLY_ANSWER = "Reply JSON only: {\"ok\": true} or {\"ok\": false, \"reason\": \"<the miss and the fix, one line>\"}."
REPLY_WITH_QUESTION = (
    "This call has a second check, apart from the items above. When a page reply misses it, answer "
    "{\"ok\": false, \"reply\": true, \"reason\": \"<the miss and the fix, one line>\"} with no item.\n"
)
# A re-ask write gives an answered item new options and carries the owner's `lastAnswer` note with no picked choice. The text is appended to
# the formatted PAGE_PROMPT, only for such a call (skill waiting-page, "Route and close"). It has no `%`, so it is
# never formatted.
NONE_DIRECTION_RULE = (
    "This call includes a re-ask: a write that gives an item new options and carries a `lastAnswer` note with no picked choice, "
    "so it asks the owner again after a \"none of these\" answer. A note that asks for other choices (cheaper, different, more) "
    "is always allowed, even with other words. Otherwise, if the note already names an act a session can take with no "
    "further pick from the owner, block it: the item should close and the note be filed as a roadmap step, or a todo record where there is no roadmap. "
    "The reason names no target."
)
# A write that sets options may widen what a shared tool accepts (decision uniform-over-variants). Appended like
# NONE_DIRECTION_RULE, only for such a call. The mark's key comes from question_form, the one home, so the text is built
# where it is used: the light-import exit paths never import question_form for it.
WIDENING_TEMPLATE = (
    "This call sets options. An option that widens what a shared tool accepts (a second accepted form, an allow-list "
    "entry, a per-repo exception) must carry `%s: true`, the JSON boolean true, not the string \"true\". Block an unmarked widening option, and name its option key in "
    "the reason. An option that only names a repo, or changes a repo to fit the shared tool, is not widening. "
    + shared_names.WIDENING_DEFINITION + " A marked option passes this rule. When unsure, allow."
)


def widening_rule():
    """The widening rule's text, with the mark's key from question_form.WIDENS_KEY."""
    import question_form
    return WIDENING_TEMPLATE % (question_form.WIDENS_KEY,)


def __getattr__(name):  # PEP 562: the module constant WIDENING_RULE costs no import until it is read
    if name == "WIDENING_RULE":
        return widening_rule()
    raise AttributeError("module %r has no attribute %r" % (__name__, name))


# A pick that fits yes or no is nudged to that form (rule style-question-form). The clause is appended like
# WIDENING_RULE; the hint is what the writer reads.
YES_NO_CLAUSE = (
    "Apart from `ok`, say whether the pick these writes ask fits a yes-or-no question: when it does, also add "
    "\"yes_no\": true beside `ok` in your answer. It is never a reason to answer {\"ok\": false}."
)
YES_NO_HINT = (
    "%s hint, not a refusal: this pick fits yes/no. Re-file it as one or more yes/no items. A shown option is never "
    "dropped from an item (rule option-letters-frozen)." % QUESTION_RULE
)
# The refusal's own text: it prints beside permissionDecision deny, so it never says "not a refusal". Both texts hold `yes/no`.
YES_NO_REFUSAL_HINT = (
    "%s hint: this write is refused for the reason given; the pick also fits yes/no, so re-file it as one or more "
    "yes/no items. A shown option is never dropped from an item (rule option-letters-frozen)." % QUESTION_RULE
)

# tool name -> (prompt, model row, timeout, rule, fallback reason)
JUDGES = {
    "Agent": (SPAWN_PROMPT, SPAWN_ROW, None, SPAWN_RULE,  # None: main reads call_timeout() for this call
              "the spawn breaks the Explore row of agent-model-cap or tells a lane to write a page item "
              "(an audit Explore: `" + EXPLORE_AUDIT_MARKER + "` on the brief's first non-blank line and no model field, "
              "which the spawn hook fills)."),
    "Workflow": (PRIVACY_PROMPT, SPAWN_ROW, None, privacy_stance.RULE,
                 "the brief calls something private that is no secret; drop that limit."),
    "AskUserQuestion": (QUESTION_PROMPT, QUESTION_ROW, None, QUESTION_RULE,
                        "the question box misses an item of the question format."),
    DATA_TOOL: (PAGE_PROMPT, QUESTION_ROW, None, QUESTION_RULE,
                "the waiting-page item misses an item of the question format."),
}
# The refusal of an ask's reply whose words the session never read.
ASK_UNREAD = (
    "this session has not read ask %s, so the owner's words there are unknown. Run ArtifactData get on collection "
    "`asks` with each doc_id named and no out_dir, then send this write again. Never write `text`: it is the owner's."
)
UNREAD_FILE = (
    "no document can be read from %s, so the write cannot be judged. Make each file_path name a readable file that "
    "holds one JSON object, then send the write again."
)
# The ArtifactData actions that write an item. Any other action exits before a heavy import.
PAGE_WRITE_ACTIONS = ("set", "update", "str_replace", "batch")


def spawn_timeout(started):
    """The spawn call's limit: the time left of its hook since `started` (limits.judge_seconds_left). Read inside main's
    try, so an unimportable limits module fails the spawn judge open with one stderr line and touches no question call."""
    import limits
    return limits.judge_seconds_left(started)


def call_timeout(tool, started):
    """The limit of tool `tool`'s one model call: the time left of its hook (limits.judge_seconds_left) since `started`,
    the hook's time.monotonic reading at the start of main(). A question or page call whose limits module cannot be imported
    has no time to wait: 0, so the call ends at once and the question is refused as Unvetted, never passed."""
    if tool in ("Agent", "Workflow"):
        return spawn_timeout(started)
    try:
        import limits
    except Exception:
        return 0.0
    return limits.judge_seconds_left(started)


def writes_an_item(args):
    """True when the call has a write on collection `items`, or an ask write that can carry a reply. Plain dict reads,
    so no heavy import."""
    writes = args.get("writes") if args.get("action") == "batch" else [args]
    return any(isinstance(w, dict) and (w.get("collection") == "items" or w.get("collection") == "asks" and _may_reply(w))
               for w in writes or [])


def _may_reply(write):
    """False for an ask write that plainly carries no reply, such as a read mark. A `file_path` write may carry one."""
    data = write.get("data")
    return write.get("field") == "reply" or "file_path" in write or isinstance(data, dict) and "reply" in data


def sets_options(write):
    """True for a judged set or update whose data has non-empty `options`."""
    data = write.get("data") if write.get("op") in ("set", "update") else None
    return isinstance(data, dict) and bool(data.get("options"))


def is_reask(write):
    """True for a judged set or update whose data has non-empty `options` and a `lastAnswer` dict with no `choice` or
    choice "none", no `done`, and a note that is a string, non-empty after strip."""
    if not sets_options(write):
        return False
    data = write["data"]
    answer = data.get("lastAnswer")
    if not isinstance(answer, dict) or answer.get("choice", "none") != "none":
        return False  # step 4 keeps a picked choice: that write is no "none of these" re-ask
    if "done" in answer:
        return False  # a task's answer: it gives no "none of these" direction
    note = answer.get("note")
    return isinstance(note, str) and bool(note.strip())


def reply_rule():
    """The rule text a page reply is judged by, read now from output-styles/shiv-stylisms.md. "" when it cannot be read:
    one stderr line says why, a missing anchor by its name, and the replies pass unjudged."""
    try:
        root = shared_names.install_root(HERE)
        lint = os.path.join(root, "lint")
        if lint not in sys.path:
            sys.path.insert(0, lint)
        import rule_audit  # the one home of the anchor reader (lint/rule_audit.py)
        with open(os.path.join(root, "output-styles", "shiv-stylisms.md"), encoding="utf-8") as handle:
            found = rule_audit.anchor_sentences(handle.read(), None)
        text = [found[REPLY_ANCHOR]]  # raises, naming the anchor, when it is missing
        if not text[0]:
            raise ValueError("anchor %s has no sentence" % REPLY_ANCHOR)
    except Exception as exc:
        print("call judge: %s not judged: %s" % (REPLY_RULE, " ".join(str(exc).split())), file=sys.stderr)
        return ""
    missing = [slug for slug in REPLY_NEIGHBOURS if not found.get(slug)]
    if missing:
        print("call judge: %s judged without anchor %s" % (REPLY_RULE, ", ".join(missing)), file=sys.stderr)
    return "\n".join(text + [found[slug] for slug in REPLY_NEIGHBOURS if found.get(slug)])


def ask_words(payload, doc_id):
    """The owner's words on ask `doc_id`, from the last read of it in the writer's transcript: an ArtifactData or db_get
    result, one JSON line per document, either {"id", "data"} or, from a cloud db_get, the bare doc. An agent's own
    transcript is read first. "" when the transcripts hold no such read, None when none can be read."""
    main_path = payload.get("transcript_path")
    if not (isinstance(main_path, str) and main_path and isinstance(doc_id, str) and doc_id):
        return None
    import _transcript
    import local_time  # _strings: the text of a result block
    paths = [main_path]
    agent = payload.get("agent_id")
    if isinstance(agent, str) and re.fullmatch(r"[A-Za-z0-9_-]+", agent):
        import own_session
        paths.insert(0, own_session.agent_transcript_path(main_path, agent))
    needle, read = doc_id.encode("utf-8"), None
    for path in paths:
        try:
            with open(path, "rb") as handle:
                read = ""
                for line in _transcript.lines_backwards_of(handle):
                    if needle not in line:
                        continue
                    try:
                        record = json.loads(line)
                        blocks = list(_transcript.tool_results(record))
                    except (ValueError, AttributeError):
                        continue
                    for block in blocks:
                        for found, data in _result_docs(local_time._strings(block.get("content"))):
                            text = data.get("text")
                            if found == doc_id and isinstance(text, str) and text.strip():
                                return text
        except OSError:
            continue
    return read


def _result_docs(texts):
    """The (id, fields) of each line of `texts` that is one JSON object. The fields are its dict `data`, else the object
    itself: a bare doc. local_time._documents takes only the wrapped shape, since its callers save what it yields."""
    for text in texts:
        for ln in text.split("\n"):  # not splitlines(): U+2028 and U+0085 inside a text must not split it
            try:
                doc = json.loads(ln)
            except ValueError:
                continue
            if isinstance(doc, dict):
                yield doc.get("id"), doc["data"] if isinstance(doc.get("data"), dict) else doc


def with_ask(entry, words):
    """The reply `entry` with the owner's words on its ask, where REPLY_PROMPT reads them."""
    if "data" in entry:
        return dict(entry, data=dict(entry["data"], ask=words))
    return dict(entry, ask=words)


def ask_replies(payload, entries):
    """(entries to judge, ids of the asks the session never read) for the reply `entries` of collection `asks`. Each
    judged entry holds the owner's words in `ask`, only as a read of the ask showed them: a `text` in the write is the
    session's own, so it is never taken for his."""
    judged, unread = [], []
    for entry in entries:
        words = ask_words(payload, entry.get("doc_id"))
        if words is None:
            print("call judge: %s not judged for ask %s: no transcript to read its words from"
                  % (REPLY_RULE, entry.get("doc_id")), file=sys.stderr)
            continue
        if not words:
            unread.append(str(entry.get("doc_id")))
            continue
        judged.append(with_ask(entry, words))
    return judged, unread


def invoke_model(*args, **kwargs):
    """The model call. A module-level name, so a test can replace it."""
    from decision_watch import invoke_model as home
    return home(*args, **kwargs)


def judge_call(row, prompt, timeout, log_as):
    """The one model call of a JUDGES entry: its row's model and effort, with the row key written out for each judge so
    lint/check_agent_models.py can read it."""
    if row == SPAWN_ROW:
        return invoke_model(prompt, timeout=timeout, shape=OK_SHAPE, row="agent spawn judge", log_as=log_as)
    if row == QUESTION_ROW:
        return invoke_model(prompt, timeout=timeout, shape=OK_SHAPE, row="question reviewer", log_as=log_as)
    raise ValueError("no judge row %r: add its call here" % (row,))


def _local_time_call(prompt, timeout, log_as):
    """The one model call of the local_time row. A caller with no session id (a test) passes no `log_as`, so the call writes
    no judge-call line; the row is written out in each call so lint/check_agent_models.py can read it."""
    if log_as is None:
        return invoke_model(prompt, timeout=timeout, shape=OK_SHAPE, row="local_time")
    return invoke_model(prompt, timeout=timeout, shape=OK_SHAPE, row="local_time", log_as=log_as)


def _ask_verdict(head, text, log_as=None):
    """The model's parsed answer, a dict with a true or false `ok`, to the owner's prompt `text` read under the prompt
    `head`: the one call of the plain asks. Raises ValueError for an error, a timeout or an answer with no true or false ok.
    `log_as` is (label, session id): the call then writes its judge-call line (decision_watch.invoke_model)."""
    verdict, error = _local_time_call(head + text, OPUS_ASK_TIMEOUT, log_as)
    if error:
        raise ValueError(" ".join(str(error).split()))
    ok = verdict.get("ok") if isinstance(verdict, dict) else None
    if ok is not True and ok is not False:
        raise ValueError("the answer has no true or false ok")
    return verdict


def _ask_judge(head, text, what, log_as=None):
    """True only when the model answers {"ok": true} to the owner's prompt `text` read under the prompt `head`. The one
    fail-closed call of the plain asks: an error, a timeout or an odd answer is False with one stderr line naming
    `what`; a plain {"ok": false} is False with none."""
    try:
        return _ask_verdict(head, text, log_as)["ok"] is True
    except Exception as exc:
        print("call judge: %s grants nothing: %s" % (what, " ".join(str(exc).split())), file=sys.stderr)
        return False


def note_odd_answer(cause):
    """Record an answer the prompt-time reader cannot take as a failed local_time judge call, so its alert names it
    (decision judge-fail-alert). The call's own shape check passed it, so invoke_model recorded nothing. `cause` is a fixed
    plain string, never the model's words. decision_watch is read from sys.modules: it is loaded by the judge call that
    answered, and a light hook pays no import for it."""
    home = sys.modules.get("decision_watch")
    if home:
        home.note_judge_failure("local_time", "error", cause)


class AskedModel(str):
    """The model family `model_ask` read: a str that also holds `timing`, the matched-field prefix of the call's durations
    (decision_watch.with_durations), which the override's grant line opens with. A caller that reads only the family
    sees a plain str."""
    timing = ""


def model_ask(text, log_as=None):
    """The model family the owner chose in the prompt `text`, when the model says it is his own present choice of one model
    for the agents (MODEL_ASK_PROMPT); False for a plain no; None for an error, a timeout, an odd answer or a yes that names no
    family of MODEL_FAMILIES, with one stderr line. The caller tells the three apart: a no keeps a held model, an
    error ends it (override.grant_model_ask)."""
    try:
        verdict = _ask_verdict(MODEL_ASK_PROMPT, text, log_as)
        if verdict["ok"] is False:
            return False
        family = str(verdict.get("model")).strip().lower()
        if family not in MODEL_FAMILIES:
            note_odd_answer("the answer names no model of the list")
            raise ValueError("the answer names no model of the list")
        from decision_watch import with_durations
        asked = AskedModel(family)
        asked.timing = with_durations(verdict)
        return asked
    except Exception as exc:
        print("call judge: model ask reads as an error: %s" % " ".join(str(exc).split()), file=sys.stderr)
        return None


def override_ask(text, log_as=None):
    """True only when the model says the owner's prompt `text` is a present request to override a refusal. Fails closed
    (_ask_judge)."""
    return _ask_judge(OVERRIDE_ASK_PROMPT, text, "override ask", log_as)


def opus_scope(text, context, log_as=None):
    """The roles the owner's earlier prompts `context` (a list of strings, oldest first) name for the plain ask `text`,
    as the model's raw role strings (a list), or None for every role. Fails open to None with one stderr line: an
    error, a timeout or an odd answer. It does not filter: override._scoped_roles is the one filter, against ASK_ROLES."""
    try:
        from override import ASK_ROLES  # the one home of the roles; a copy would drift
        prompt = (OPUS_SCOPE_PROMPT % ", ".join(ASK_ROLES) + text + "\n\nEarlier prompts:\n"
                  + "\n".join("- " + " ".join(entry.split()) for entry in context))
        verdict, error = _local_time_call(prompt, OPUS_SCOPE_TIMEOUT, log_as)
        if error:
            raise ValueError(" ".join(str(error).split()))
        if verdict.get("ok") is not True:
            return None
        roles = verdict.get("roles")
        if not isinstance(roles, list) or not all(isinstance(role, str) for role in roles):
            note_odd_answer("the answer has no list of roles")
            raise ValueError("the answer has no list of roles")
        return roles
    except Exception as exc:
        print("call judge: opus scope grants every role: %s" % " ".join(str(exc).split()), file=sys.stderr)
        return None


# The page-item brief rule (rule questions-go-to-owner) is PAGE_ITEM_CLAUSE, a prompt clause the model reads; it adds one
# sentence to the spawn prompt. Code only picks the briefs that get that call: a brief that names the page. Measured by the
# round-3 reviewer on 4,810 real Agent calls since Dec 6, 2026 (read Dec 13, 2026): 788 (16%) match NAMES_PAGE; with the
# Explore spawns on haiku or no model, 906 (19%) reach the model. A brief that does not name the page cannot order an item on it.
NAMES_PAGE = re.compile(r"waiting[- ]?page|export_page", re.I)  # glossary-ok: matches the words a brief uses
BRIEF_WORDS_MIN = 60  # a non-Explore brief under this many words was never read for the rule
PAGE_ITEM_CLAUSE = (
    "\nThis brief names the page, so judge one more rule. Flag a brief that tells a lane to write, post or add a "
    "waiting-page item: the lane puts its question in its report, and the orchestrator writes the item (rule "
    "questions-go-to-owner). A brief that forbids the lane to write a waiting-page item is fine; never flag it. A brief that only "
    "cites or reads an item, or says who else writes it, is fine. Block only on a clear breach; when unsure answer "
    "{\"ok\": true}. Same reply JSON as above."  # glossary-ok: "waiting-page item" is the name the question-form records use for the thing the judge reads
)


def names_page(args):
    """True for a spawn whose brief names the page, so the model reads it for the page-item rule. Skips
    claude-code-guide, a resume, and a non-Explore brief under BRIEF_WORDS_MIN words, as main's prompt did, and any brief that is no string."""
    brief = args.get("prompt")
    kind = str(args.get("subagent_type")).strip().lower()
    if not isinstance(brief, str) or args.get("resume") or kind == "claude-code-guide":
        return False
    if kind != "explore" and len(brief.split()) < BRIEF_WORDS_MIN:
        return False
    return bool(NAMES_PAGE.search(brief))


def filled_audit(args):
    """True for a call with no model whose brief's first non-blank line carries the audit marker: the guard fills the audit
    Explore row's model (spawn_fill), so no model rule is left to judge. Its callers have checked the role."""
    if str(args.get("model") or "").strip():
        return False
    from guard_agent_spawn import marker_hits  # lazy: it imports guard_core, paid for only by an Explore with no model
    return ("audit", None) in marker_hits(args.get("prompt"))


def spawn_judged(args):
    """True for the one spawn the model reads: an Explore spawn whose model field names haiku, or is missing with no audit
    marker (filled_audit), for the audit-Explore row of agent-model-cap. A builder, reviewer, test-author or any other
    role, and an Explore on sonnet, opus or any other model, pass with no call. explore_off_model is the wider test
    (neither sonnet nor opus, a filled audit aside) for which refuse() takes the narrower grant."""
    if str(args.get("subagent_type")).strip().lower() != "explore":
        return False
    model = str(args.get("model") or "").strip().lower()
    if filled_audit(args):
        return False
    return not model or "haiku" in model


def workflow_text(args, cwd):
    """The text of a Workflow call that can hold a brief: its script, or the file `scriptPath` names (from `cwd`), and its args. A file that
    cannot be read raises, so main allows the call with one stderr line. A saved workflow named by `name` is not read."""
    script = args.get("script")
    if args.get("scriptPath"):  # it takes precedence over `script`, as the tool reads it
        with open(os.path.join(cwd or "", args["scriptPath"]), encoding="utf-8", errors="replace") as handle:
            script = handle.read()
    given = args.get("args")
    parts = [script, given if isinstance(given, str) or given is None else json.dumps(given, ensure_ascii=False)]
    return "\n".join(part for part in parts if isinstance(part, str))


def cite_of(rule):
    """The record a refusal under `rule` cites."""
    return {SPAWN_RULE: SPAWN_CITE, REPLY_RULE: REPLY_CITE, privacy_stance.RULE: PRIVACY_CITE}.get(rule, QUESTION_CITE)


def explore_off_model(tool, args):
    """True for an Explore spawn whose model field is neither sonnet nor opus, and not left to the fill (filled_audit): a
    model guard."""
    if tool != "Agent" or str(args.get("subagent_type")).strip().lower() != "explore":
        return False
    model = str(args.get("model") or "").lower()
    return "sonnet" not in model and "opus" not in model and not filled_audit(args)


def refuse(payload, tool, args, rule, reason, verdict=None, context=""):
    """Refuse through guard_core.refuse(), which lets an owner override lift it. refuse() exits. A refusal the model
    gave passes its `verdict`, whose durations open the line's matched field (decision_watch.with_durations).
    A non-empty `context` is the refusal's own hint: it rides the deny, or the lift line when an override lifts the
    refusal, as additionalContext. It never changes the decision or reason."""
    reason = reason.strip()
    if reason.startswith(rule):
        reason = reason[len(rule):].lstrip(" :-")
    off_model = explore_off_model(tool, args)  # a model guard: only an override the owner typed lifts it
    text = reason + " " + cite_of(rule)  # the text both paths below carry
    try:
        import guard_core
        guard_core.set_log_session(payload.get("session_id"))
        guard_core.set_override_context(payload.get("session_id"), payload.get("agent_id"), hook="call_judge.py")
        guard_core.set_override_veto(lambda: False)
        matched = ""
        if verdict:  # a refusal made before any model call imports nothing more, so an import error cannot cost it its override check or log line
            from decision_watch import with_durations
            matched = with_durations(verdict)
        # A grant of another rule (the privacy finding on such a spawn) does not carry the Explore row.
        guard_core.refuse(tool, "deny", rule, text, matched, context=context, typed_only=off_model,
                          blanket_only=off_model and rule != SPAWN_RULE)
    except Exception:  # no guard_core: no override can be read, so the refusal stands
        pass
    out = {"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                  "permissionDecision": "deny",
                                  "permissionDecisionReason": rule + ": " + text}}
    if context:
        out["hookSpecificOutput"]["additionalContext"] = context
    home = sys.modules.get("decision_watch")  # guard_core is missing here, so its merge (guard_core.with_judge_alert) cannot run
    if home:
        out = home.with_judge_alert(out)
    print(json.dumps(out))
    PRINTED.append(True)  # hook_main() adds the alert only to a call that printed nothing; this object carries its own
    return 0


def allow(context):
    """Allow the call. A non-empty `context` is printed as PreToolUse additionalContext."""
    if context:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": context}}))
    return 0


UNVETTED_REMEDY = (
    "the past-ruling check could not run (%s), so this question would reach the owner unchecked. Add the line "
    "`Unvetted: <why it could not be checked>` to the question (a page item: to `context`) and send it again. "
    "The owner then reads it marked as unchecked.")


# What a review answers. `rule` is "" on an allow and `context` is then the allow's own context; on a refusal `rule` names it,
# `reason` is its text before refuse()'s cite and `context` its hint. `verdict` is the model's own answer, or None.
Review = collections.namedtuple("Review", "rule reason context verdict")


def passed(context="", verdict=None):
    return Review("", "", context, verdict)


def failed_open(exc):
    """The one stderr line of a call that could not be judged."""
    print("call judge failed open: %s" % " ".join(("%s: %s" % (type(exc).__name__, exc)).split()),
          file=sys.stderr)


def unvetted(rule, why, units, verdict=None):
    """The check could not run. Refuse with the Unvetted remedy, unless every question's own text carries the
    `Unvetted:` line (a session cannot write it ahead of time to skip a check that can run). A model answer that was
    no usable verdict passes its `verdict`, so the line carries that call's durations."""
    import question_form
    if all(question_form.has_unvetted(marker) for marker, _ in units):
        return passed()
    return Review(rule, UNVETTED_REMEDY % why, "", verdict)


FORM_ITEM_REASON = re.compile(r"\W*(?:item\s*)?[1-7]\b", re.I)
# An opener marks item 8 only as "8." "8:" "8)" or "Item 8"; a bare leading 8 may be a count ("8 options is too many").
PAST_ITEM_REASON = re.compile(r"\W*(?:item\s*8\b|8[.:)](?!\d))", re.I)
ITEM_MARK_STRING = re.compile(r"[1-8]")


def item_mark(verdict):
    """The item number 1 to 8 the verdict's own `item` field names, or None. A whole number counts as an int, a float
    with no fraction (8.0) and a one-digit string ("8") too; a boolean marks nothing. Both refusal checks read it here."""
    item = verdict.get("item")
    if isinstance(item, bool):
        return None
    if isinstance(item, str) and ITEM_MARK_STRING.fullmatch(item.strip()):
        item = int(item.strip())
    elif isinstance(item, float) and item % 1 == 0:
        item = int(item)
    return item if isinstance(item, int) and 1 <= item <= 8 else None


def form_refusal(verdict, reason) -> bool:
    """Whether the judge's refusal is of a form item (1 to 7), not the past-ruling item. The verdict's own `item` field
    decides when it names an item (item_mark); without one, the reason's opener does (FORM_ITEM_REASON)."""
    item = item_mark(verdict)
    if item is not None:
        return item <= 7
    return bool(FORM_ITEM_REASON.match(reason))


def past_ruling_item(verdict, reason) -> bool:
    """Whether the judge's refusal is of the past-ruling item (8). The verdict's own `item` field decides when it names
    an item (item_mark); without one, the reason's opener does (PAST_ITEM_REASON)."""
    item = item_mark(verdict)
    if item is not None:
        return item == 8
    return bool(PAST_ITEM_REASON.match(reason))


def past_ruling_context(payload, units):
    """(prompt tail, candidate ids, unreadable sources, candidates) for the questions in `units`. Prints the one stderr
    line for the sources not searched. The only process of a judged call besides the model runs here."""
    import question_form
    cwd = payload.get("cwd") or ""
    candidates, unknown = question_form.past_rulings(" ".join(words for _, words in units),
                                                     question_form._git_root_of(cwd) or cwd or os.getcwd())
    print(question_form.unknown_line(unknown), file=sys.stderr)
    return (question_form.candidates_block(candidates, unknown, [words for _, words in units]),
            question_form.candidate_ids(question_form.shown_candidates(candidates, unknown)),
            question_form.unreadable_sources(unknown), candidates)


def _review(payload, tool, shown, units, started, replies=(), ruled="", reask=False, widening=False, page_named=False,
            private_only=False):
    """The one model review of a judged call, a Review: the past rulings of `units`, the prompt, the one model call and the
    reading of its answer. `private_only` judges a brief for a privacy limit alone. It prints nothing on stdout, never calls refuse() and never exits."""
    try:
        prompt, row, timeout, rule, fallback = JUDGES["Workflow" if private_only else tool]
        if units:
            import question_form
        tail, ids, candidates = "", [], []
        if units:
            tail, ids, unreadable, candidates = past_ruling_context(payload, units)
            if unreadable:
                return unvetted(rule, "; ".join(unreadable), units)
        full = prompt % shown if shown else ""
        if page_named:
            full += PAGE_ITEM_CLAUSE
        if reask:
            full += "\n" + NONE_DIRECTION_RULE  # after `%`, so the rule's text never meets the formatter
        if widening:
            full += "\n" + widening_rule() + "\n" + YES_NO_CLAUSE
        private = privacy_stance.clause(PRIVACY_ANSWER) if privacy_stance.mentions(shown) else ""
        if private:
            full += "\n" + private
        elif private_only:
            return passed()  # the stance could not be read, and this call has no other rule
        full += tail  # the past rulings stay right after the judge items' reply line
        if replies:
            check = REPLY_PROMPT % (ruled, json.dumps(replies, ensure_ascii=False))
            if shown:
                full += "\n" + REPLY_WITH_QUESTION + check
            else:
                full, row, rule = check + REPLY_ANSWER, SPAWN_ROW, REPLY_RULE
                fallback = "the reply is not in proportion to the owner's comment."
        if timeout is None:
            timeout = call_timeout(tool, started)  # read last: the reads above count against the time left
        try:
            verdict, error = judge_call(row, full, timeout, (tool, payload.get("session_id")))
        except Exception as exc:  # the model call's own modules did not load (a lost limits.py is one cause)
            if not units:
                raise
            verdict, error = None, "the judge could not run (%s: %s)" % (type(exc).__name__, exc)  # a question is never passed unjudged
    except Exception as exc:
        failed_open(exc)
        return passed()
    if error and units:  # a question is never judged silently: no verdict means Unvetted
        return unvetted(rule, " ".join(str(error).split()), units)
    if error:
        print("call judge failed open: %s" % " ".join(str(error).split()), file=sys.stderr)
        return passed()
    # `widening` is true only for judged page writes with options, so a box never gets the hint. The hint rides an
    # allow and the refusal of the model's own answer, once per call.
    marked = bool(widening and verdict.get("yes_no") is True)
    hint = YES_NO_HINT if marked else ""
    if verdict.get("ok") is False:
        reason = verdict.get("reason")
        reason = reason if isinstance(reason, str) and reason.strip() else fallback
        if replies and verdict.get("reply") is True:  # a marked reply miss in a call that also judged a question
            return Review(REPLY_RULE, reason, "", verdict)
        # The mark alone names a privacy finding. An item-8 answer may name the same record as a past ruling, and stays one.
        if private and verdict.get("privacy") is True and not past_ruling_item(verdict, reason):
            return Review(privacy_stance.RULE, reason, "", verdict)
        cite = question_form.ruling_cite(reason, ids) if units else ""
        if cite == "bogus":  # the answer cites a record the model was not shown: no usable verdict
            return unvetted(rule, "the review cited a record that was not in the list", units, verdict)
        # A form refusal (item 1 to 7) keeps its rule and its text, whatever ids it names.
        past = bool(cite) and not form_refusal(verdict, reason)
        if past:
            # A listed ruling named in a unit's own Based on (ruling) line passes that unit by code, whatever the judge
            # answered. The text holds none of the judge's words; its labels only narrow which units are refused.
            texts = [words for _, words in units]
            reason = question_form.past_ruling_text(reason, ids, candidates, texts, verdict.get("questions"),
                                                    "\n".join(texts))
            if not reason:
                return passed(hint, verdict)
        if units and not past and past_ruling_item(verdict, reason):
            reason = question_form.NO_RULING_NAMED_TEXT  # an item-8 answer that names no listed ruling: none of its words go in
        return Review(question_form.PAST_RULING_RULE if past else rule, reason,
                      YES_NO_REFUSAL_HINT if marked else "", verdict)
    return passed(hint, verdict)


def review_page_writes(payload, judged, replies, ruled, started):
    """The review of a page's item and reply writes, a Review, for this hook and the page's store writer. `judged` is what
    question_form.judged_item_writes gives, `replies` the reply entries with the owner's words already in them, `ruled` the
    reply rule's text, `started` the time.monotonic reading the call's limit counts from. It prints nothing on stdout,
    never calls refuse() and never exits."""
    try:
        import question_form
        shown = json.dumps(judged, ensure_ascii=False) if judged else ""
        units = question_form.page_units(judged)
        reask = any(is_reask(w) for w in judged)
        widening = any(sets_options(w) for w in judged)
        asked = question_form.page_consult_units(judged, payload.get("cwd") or "")
        if asked:  # a refuter of this session read the card before he does (decision plan-refuter)
            import guard_search_claim
            why = guard_search_claim.consult_refusal(asked, payload.get("transcript_path"), payload.get("cwd") or "")
            if why:
                return Review(guard_search_claim.CONSULT_RULE, why, "", None)
    except Exception as exc:
        failed_open(exc)
        return passed()
    return _review(payload, DATA_TOOL, shown, units, started, replies, ruled, reask, widening)


def _artifact_data(tool, args):
    """as_artifact_data from lint/_transcript.py, the one home of the db_write mapping, imported the way decision_watch and
    feedback_guard import it. Only a call the matcher sends here pays it, and it never imports guard_core (about 60 ms)."""
    lint = os.path.join(shared_names.install_root(HERE), "lint")
    if lint not in sys.path:
        sys.path.insert(0, lint)
    import _transcript
    return _transcript.as_artifact_data(tool, args)


def _unread_files(args, cwd):
    """The `file_path` of each write of a db_write_files call whose document does not read as a JSON object. Every check
    reads such a document from the file, so one that does not read would pass them all."""
    import question_form
    return [str(w.get("file_path")) for w in args.get("writes") or []
            if w.get("op") != "delete"
            and (w.get("collection") in ("items", "asks") or (w.get("collection"), w.get("doc_id")) == ("meta", "page"))
            and not isinstance(question_form._write_data(w, cwd), dict)]


def _box_route_refusal(payload):
    """lint/report_guard.py box_problem for this box, or "" (step question-reaches-writer). A transcript that cannot be
    read or judged passes: the model judge below still reviews the question."""
    path = payload.get("transcript_path")
    if not path:
        return ""
    try:
        lint = os.path.join(shared_names.install_root(HERE), "lint")
        if lint not in sys.path:
            sys.path.insert(0, lint)
        import _transcript
        import report_guard
        return report_guard.box_problem(_transcript.read_transcript(path),
                                        {"transcript_path": path, "cwd": payload.get("cwd")}) or ""
    except Exception as exc:
        print("box route check failed open: %s" % type(exc).__name__, file=sys.stderr)
        return ""


PRINTED = []  # [True] once the no-guard_core refusal in refuse() has printed its object


def hook_main():
    """The hook's entry: main() judges the call and, when it printed nothing, a failed judge call's alert goes out. A refusal
    through guard_core.refuse exits after it prints, with the alert inside its object."""
    code = main()
    if not PRINTED:
        home = sys.modules.get("decision_watch")  # loaded by a judge call; a call that made none pays no import
        if home:
            home.emit_judge_alert()
    return code


def main():
    started = time.monotonic()
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        tool, args = payload.get("tool_name"), payload.get("tool_input")
        if tool not in JUDGES:  # a db_write reads as the ArtifactData write it stands for
            if shared_names.is_page_call(tool, args):
                tool, args = _artifact_data(tool, args)
            if tool not in JUDGES:
                return 0
        if not isinstance(args, dict):
            raise ValueError("tool_input is not an object")
        page_named = tool == "Agent" and names_page(args)
        private_only = tool == "Workflow"
        if tool == "Agent" and not (page_named or spawn_judged(args)):
            if not privacy_stance.limits(args.get("prompt")):
                return 0
            private_only = True
        units = []  # (Unvetted marker text, words) of each question this call asks the owner
        shown = ""
        if private_only:
            shown = workflow_text(args, payload.get("cwd")) if tool == "Workflow" else args["prompt"]
            if not privacy_stance.limits(shown):
                return 0
        elif tool == "AskUserQuestion":
            import question_form
            code_rule, matched = question_form.chat_hit(args)
            if code_rule:
                reason = "%s (%s)" % (question_form.CHAT_REASONS[code_rule], matched)
                return refuse(payload, tool, args, code_rule, reason)
            if not payload.get("agent_id"):  # an agent's box is not this session's question
                why = _box_route_refusal(payload)
                if why:
                    return refuse(payload, tool, args, QUESTION_RULE, why)
            shown = json.dumps(args, ensure_ascii=False)
            units = question_form.chat_units(args)
            if units:  # a none of the sheet or the repo in a box rests on an item-search 0 hits line, or the box is refused
                import guard_search_claim  # the send-side family: one reader of a Sheet check line, shared with Stop
                claimed = "\n".join(words for _, words in question_form.chat_units(args, sources=True))
                why = guard_search_claim.box_refusal(claimed, payload.get("transcript_path"))
                if why:
                    return refuse(payload, tool, args, guard_search_claim.RULE, why)
                why = guard_search_claim.prior_box_refusal([words for _, words in units], payload.get("transcript_path"))
                if why:
                    return refuse(payload, tool, args, guard_search_claim.PRIOR_BOX_RULE, why)
                if not payload.get("agent_id"):  # an agent's box is not this session's question
                    why = guard_search_claim.consult_refusal(question_form.consult_units(args),
                                                             payload.get("transcript_path"), payload.get("cwd") or "")
                    if why:
                        return refuse(payload, tool, args, guard_search_claim.CONSULT_RULE, why)
        elif tool == DATA_TOOL:
            if shared_names.page_db_method(payload.get("tool_name")) == "write_files":
                unread_files = _unread_files(args, payload.get("cwd") or "")
                if unread_files:
                    return refuse(payload, tool, args, QUESTION_RULE, UNREAD_FILE % ", ".join(unread_files))
            if args.get("action") not in PAGE_WRITE_ACTIONS or not writes_an_item(args):
                return 0
            import question_form
            import override  # the writer's record id, as guard.py reads it; the payload's id is a local UUID
            hit, writes = question_form.page_item_hit(args, payload.get("cwd") or "", override.remote_session_id())
            judged = [] if hit[0] else question_form.judged_item_writes(writes, payload.get("cwd") or "")
            replies = [] if hit[0] else question_form.reply_item_writes(writes, payload.get("cwd") or "")
            asked = [] if hit[0] else question_form.reply_item_writes(
                question_form.ask_writes(args, payload.get("cwd") or ""), payload.get("cwd") or "")
            ruled = reply_rule() if replies or asked else ""
            if not ruled:
                replies = asked = []
            asked, unread = ask_replies(payload, asked)
            if unread:
                return refuse(payload, tool, args, REPLY_RULE, ASK_UNREAD % ", ".join(unread))
            replies += asked
            if not (judged or replies):  # guard.py refuses a hit; no write carries a question or a reply to judge
                return 0
        else:
            shown = json.dumps(args, ensure_ascii=False)
    except Exception as exc:
        failed_open(exc)
        return 0
    if tool == DATA_TOOL:
        got = review_page_writes(payload, judged, replies, ruled, started)
    else:
        got = _review(payload, tool, shown, units, started, page_named=page_named, private_only=private_only)
    if got.rule:
        return refuse(payload, tool, args, got.rule, got.reason, got.verdict, got.context)
    return allow(got.context)


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(hook_main())
