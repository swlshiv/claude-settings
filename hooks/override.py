"""The owner override (decision owner-override): the one home of granting, spending and
reading it.

The owner starts a prompt with the word `override`. hooks/local_time.py, the prompt hook, calls grant().
refuse() in hooks/guard_core.py calls take() before it prints a deny or an ask, unless the veto that
judge() in hooks/guard.py registers finds an act no override lifts (decision owner-override).

An override is the file <config dir>/state/override/<session_id>.json, {"kind": "once"|"timed",
"until": ISO-8601 UTC}. It covers the session that typed it, and the session that receives a relay whose quote equals one
whole record the owner typed in the sender's chat, carried by an open roadmap step (grant_relayed). state/ is frozen against Claude's
writes, so a session cannot grant itself an override. It is valid only while now < until.
  once   `override`, or `override <reason>`: the next refused act, or 10 minutes. An agent's call
         never spends it. The reason, on one line, goes to guard.log.
  timed  `override 15m`, `override 2h`, `override 15` (minutes): every refused act until the end.
         It reaches agents. The owner picks the length, so there is no cap.
  A scoped grant names one rule and lifts only that rule's refusals (decision owner-override: the override is as narrow as
  the block). `override <rule-id>` is a one-act grant of that rule, `override <rule-id> <n>[m|h]` a timed one. The one-act
  id is accepted only when this session's guard.log holds a refusal of it within ONCE_WINDOW of the prompt (_recent_refusal).
  The timed id is accepted on a refusal of it in the log's tail (the last 256 KiB), else when the rule list names it (_known_rule), so it may be typed
  in advance. An unknown id grants nothing: a hyphenated word that is no such rule is no reason either. A bare `override`, or one
  with a reason, binds to the rule of the newest refusal made by the session's own calls in that window, else the newest
  made by an agent (_recent_refusal; an agent's rule is lifted by `override <rule-id>`), and is the blanket one-act
  override only when the log holds none. The file's kind is `once-rule` or `timed-rule` with a `rule` field, a kind
  an older reader does not know, so it reads UNREAD and the refusal stands. timed_live ignores it unless asked for that
  rule. A scoped one-act grant lifts the next refusal of its rule, by the session or by one of its agents (owner, 22:15 CST Dec 3 2026, question 85a),
  and every refusal of that rule in the call that spends it (take, `lifted`); the blanket one-act override still never
  reaches an agent.
  `override off` ends any override at once. `override`, `override <n>[m|h]` and `override off` mean
  that only as the whole prompt: a word after the length or after `off` is ambiguous, so it grants
  nothing on this route (an intended "off" must never become a grant). A whole line that is a keyword form
  (`override`, `override <n>[m|h]`, `override off`, `override: <reason>`) inside a prose message grants the same, only for an owner-typed prompt:
  the gates of the plain asks (_owner_ask) refuse a notice, a fired task, an agent's `source` and a cloud session's seed brief. A line inside a backtick or tilde fence, an
  indented code line, or a pasted or notice block grants nothing, and neither does a word inside a sentence.
  A plain ask (`yes override that`, `override that for 15 minutes please`) writes the same file when a model judges the
  prompt to be the owner's own present request to override a refusal (grant_override_ask, call_judge.override_ask). Cost:
  one model call, only for an owner prompt that holds the whole word `override` outside backtick code spans and
  passes the gates below; none for any other prompt. The call fails closed. The rules:
    - The gates are the model ask's, one helper (_owner_ask): payload `source`, a notice start, pasted and notice blocks
      cut, a fired-task block, a promptSource `system` record, a cloud session's seed prompt.
      Also session_wrote: text the session scheduled, a `claude -p` run, a child session's header (grants nothing; the first-word form too).
    - No judge call and no new grant for: no whole word `override` outside code spans (a pasted refusal line from
      offer() holds it only inside them), a NEGATIONS word or `off` within NEGATION_SPAN words of it, a `?`, two
      lengths, a decimal or compound length, or the whole word `opus` (the model ask owns it, and it takes no prompt that holds
      `override`).
    - One length sets the time: `15m`, `15 minutes`, or a bare number right after a first word `override` (minutes).
      None: a one-act override. A judge yes for a first-word `override` with a reason and no length stays main's
      one-act override.
    - grant() defers (returns None) only for a first word `override` whose rest is no whole keyword form and holds a
      length. grant_override_ask then answers every outcome but a judge yes with grant()'s own result (a reason form:
      a one-act override, with the reason logged; `override 15m please`: nothing). A judge no or error never widens a
      one-act override to a timed one.
An in service grant (decision in-service) turns off the refusals of one guard rule id or one hook file until the owner ends
it: no timer. The owner types `in service <name>` (every session), `in service here <name>` (this session and its agents) or
`in service off [<name>]`, as the whole prompt or a whole line of a prose prompt, through the same gates as the plain asks
(_owner_ask). It is the file <config dir>/state/override/service/<name>.json, {"kind": "service", "name": <name>, "id"} and,
for `here`, "session": <session id>. It lives in its own folder, so it never replaces an override or a held model, and a
lift reads it before the one-act override (take), so a lift spends nothing. The name is checked when the grant is typed
(_service_refusal): SERVICE_NEVER and a hook with no refuse() lift point grant nothing. A file that cannot be read is no
grant: the refusal stands and the log gets SERVICE_UNREAD. A hook name lifts only the refusals that hook makes (take
gets the hook's file name from set_override_context in guard_core).

A held model is the file <config dir>/state/override/opus/<session_id>.json, {"kind": "opus", "until": ISO-8601 UTC,
"role": null, one role, or a sorted list of 2 or more roles, "model": a family of MODEL_FAMILIES, "at", "said"} and, for an
ask with no length of its own, "end": "report". It lives beside the override, so the two never replace each other, and it
reaches agents. The folder and the kind keep the name `opus` from when the file held Opus alone. A file with no `model`
(a keyword grant left on disk from before that route was retired) holds Opus until its time, and `opus off` ends it.
One rule lifts a spawn above its role's model (decision agent-model-cap): the owner's own typed words name that model
for the work, or he types `override`. There is no keyword form: `opus 2h`, `opus builders 2h` and `fable 1h` are plain
words, judged as `use opus for the reviewers` is. A held model lifts only a spawn on its own model: a held sonnet lifts
no Opus spawn, and a held Fable lifts a Fable spawn only. An Opus hold lifts the Opus spawn refusal of guard rule
agent-model-cap, never that rule's settings-write ask.
A plain ask (`use opus for the reviewers`, `opus builders 2h`, `run it on haiku`) writes the file when a model judges
the prompt to be the owner's own present choice of one model for the agents (grant_model_ask, call_judge.model_ask).
Cost: a prompt that names no model makes no call and reads no file. One that names a model costs one tail read, one Haiku
call and one file write or delete, plus one scope call (call_judge.opus_scope) only when the call says yes for Opus or
Fable, the ask names no role and the transcript tail holds an earlier owner prompt. The call fails closed: an error or an
odd answer writes nothing. The rules of the words:
    - The gates are the override ask's, one helper (_owner_ask), and the reply quotes are cut too (_strip_quotes): payload
      `source`, a notice start, pasted and notice blocks, a fired-task block, a promptSource `system` record, a cloud
      session's seed prompt (no earlier owner turn), and a local seed turn (_seed_turn). No call for a prompt that holds
      the whole word `override` outside code spans: the override ask judges it.
    - The override words and the model ask read what follows the app blocks at the start of the prompt (_typed: whole
      <system-reminder> blocks that a blank line closes, or that one newline chains to the next block) as the owner's
      typed words. A prompt that is only app blocks, an unclosed block, a fired task's block and any frame (a
      NOTICE_FRAMES one such as <side-sessions-event> or <ci-monitor-event>, a peer or agent message) grant nothing.
    - A model whose every mention is negated (model_mentions: `Do not use opus`) is no choice: nothing is written,
      whatever the judge says. The judge's answer must name a model the words name.
    - The roles the ask names are held, two or more as a list, only when a plain list joins them (PLAIN_LIST: commas,
      and, or, &, plus); any other words between two roles: no hold. A role word with a NEGATIONS word (not, no, don't,
      never, except, without, or an exclusion word such as skip or instead) within three words before or after it: no hold.
      A role word is MODEL_ROLES: its name, its plural, or `explorer(s)`.
    - A prompt that names two models in one sentence, neither negated (`use sonnet or even opus`), holds nothing: the
      agents run their role's model (_names_two_models, decision agent-model-cap). `use sonnet, not opus` holds sonnet.
    - An ask for Opus or Fable that names no role takes its roles from the owner's earlier typed prompts (decision
      owner-override: scope from context, fall back to every role), before the ask only. _context_prompts reads them from
      the one tail read (_tail_prompts), through the one owner-turn test (_owner_text), each through _strip_blocks,
      less a cloud session's seed brief (_seed_record), and scope_judge says which roles they name. Context only narrows
      the hold: the yes/no call sees the ask alone, and it never turns a no into a hold. No earlier prompt, or a scope
      read that fails, errs or names no role in ASK_ROLES: every role for the length, and it never asks. The every-role
      file is written before the scope read and narrowed after it, so a process killed in the read (the hook's timeout)
      leaves every role, with no `opus-grant` line.
    - Two or more lengths, a decimal (`1.5h`) or a compound (`1h30m`): no hold. One length sets the time: `<n>m`, `<n>h`,
      or spelled: hour(s), hr(s), min(s), minute(s). None: the hold ends at the session's next report, at the owner's next
      typed prompt after the one that named it, or after DEFAULT_ASK_LENGTH, whichever comes first (the one reader,
      model_override, tells that from the transcript, and the guard and the turn-end model line both call it).
A held model ends on a judge yes for another model (the file is replaced), on a judge error or timeout (the file is
deleted), on his end words `no <model>` and `<model> off` as the whole prompt (no judge call), on a turn that negates it
with no un-negated mention of it (a judge no deletes the file; the guard reads that turn too, so a call before the hook
deletes it sees no hold), at the next report or the owner's next typed prompt for an ask with no length (the flow's end), and at its `until`. A judge no that does not
negate it keeps it. An old model-less file ends on `opus off` and its `until` only.
A step grant also lifts that spawn, and nothing else: the owner's grant that triage writes on the lane's
roadmap step (decision agent-model-cap). It lifts the model its `words` field names, Opus or Fable. take() reads it only
on a spawn refusal that no held model lifted, from the local ref origin/<record branch> in the call's cwd, never fetched: two
git starts (ls-tree, then cat-file --batch) read the step folder (lint/ruled_store.py step_records). The lane id is session_<x> for env CLAUDE_CODE_REMOTE_SESSION_ID=cse_<x>, else the
payload's session id. Exactly one step must bind the lane, with status not done and a grant whose role
is null or the spawn's role. A record that names the lane and has the wrong shape, or a step file that is no JSON object when no record lifts, logs STEP_UNREAD.
A file that is missing, unreadable or corrupt is no override. take() never raises into the guard: an
error means no override, so the refusal stands.

A one-act override is spent by creating its claim marker, <override file>.<digest>.claim, with O_EXCL: of
calls racing for one override, exactly one creates it. A rename is no claim on Windows, where it acts on
an open handle: two racers that opened the file both rename it, and both win (CI, run 40296652083).
The digest names the override's own bytes, and each grant writes a new id, so a marker spends only the
override it was made for. The spent override file stays until a grant replaces it: a delete would make it
unreadable to a Windows racer mid-delete (CI, run 40303298492). grant() deletes markers older
than CLAIM_KEEP.
"""
import bisect
import functools
import glob
import hashlib
import inspect
import json
import os
import re
import sys
import uuid
from datetime import datetime, timedelta, timezone

try:  # stdlib only: the one home of the machine-text tags, the model list and the config dir
    from shared_names import (CHECKIN_TEXT_FIELDS, CLOUD_EVENT_HEADS, MACHINE_TAGS, MODEL_FAMILIES, NOTICE_FRAMES, PEER_FRAME_TAGS,
                              config_dir, relay_line_re)
    NOTICE_TAGS = MACHINE_TAGS + NOTICE_FRAMES + CLOUD_EVENT_HEADS
except ImportError:  # a missing or stale helper: the keyword grants still run, the plain ask and a relay grant nothing
    NOTICE_TAGS = ()
    PEER_FRAME_TAGS = ()
    relay_line_re = None
    MODEL_FAMILIES = ()
    CHECKIN_TEXT_FIELDS = {}

    def config_dir():  # a copy by need: an override file must stay readable while the helper lands late
        return os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")

ONCE_WINDOW = timedelta(minutes=10)  # how long a one-act override waits for its act
CLAIM_KEEP = 2 * ONCE_WINDOW.total_seconds()  # seconds; past it, a marker's override has ended
# The first word, then one mark (`,` `.` `!` `;` or a dash) that is dropped, then the rest. A mark counts
# only with whitespace or the end after it, so `override.py` and `override-15m` grant nothing. A bare
# `:` counts as on main (`override:reason`).
PROMPT = re.compile(
    r"\s*override(?:(?=\s|$)\s*(?::|[,.!;\-\u2013\u2014](?=\s|$))?|:|[,.!;\-\u2013\u2014](?=\s|$))\s*(.*)",
    re.I | re.S)
WORD = re.compile(r"(?:(off)|(\d+)([mh])?)", re.I)  # `off` or a length, as the whole rest
# The plain ask (grant_model_ask): the whole word, the blocks that are not the owner's words, a word that may name a
# role, and a length (bounded by non-word characters, so `12 mhz` is none).
_FAMILIES = "|".join(MODEL_FAMILIES) or "(?!)"  # an empty list (a stale helper) matches nothing
MODEL_WORD = re.compile(r"(?<![A-Za-z])(%s)(?![A-Za-z])" % _FAMILIES, re.I)  # also inside claude-sonnet-5-5
# His end words for a held model, as the whole prompt: `no sonnet`, `sonnet off`, `opus off`.
END_WORD = re.compile(r"(?:no\s+(%s)|(%s)\s+off)\s*[.!]?" % (_FAMILIES, _FAMILIES), re.I)
# A reply Claude wrote that he pasted back: the marker comment of a numbered reply and each line that starts with `>`.
REPLY_QUOTES = re.compile(r"<!--\s*reply\b[^>]*-->|^[ \t]*>.*$", re.I | re.M)


def _frame_heads(tags):
    """{tag name: the pattern of what must follow it for the tag to open a frame} for the names in `tags` (NOTICE_TAGS), so the
    lists in shared_names stay the one home: any blank or `>` for a name that a list holds bare, else each listed ending
    (`<event source=...>` needs a blank, so `<event>` is none; `<channel source=` needs that attribute)."""
    ends = {}
    for name, end in (hit for tag in tags for hit in re.findall(r"<([\w-]+)([^\w-].*)", tag, re.S)):
        ends.setdefault(name, set()).add(end)
    return {name: r"(?=[\s>])" if ">" in found else "(?=%s)" % "|".join(sorted({re.sub(r"^\s", r"\\s", end) for end in found}))
            for name, found in ends.items()}


FRAME_NAMES = _frame_heads(NOTICE_TAGS)
# Where a block may open: a pasted block's tag, a frame's tag (its group is the name), or a bracket line.
BLOCK_OPEN = re.compile("|".join(
    [r"(?P<pasted><pasted_content\b)",
     r"<(?:%s)" % ("|".join("(?P<f%d>%s)%s" % (n, re.escape(name), FRAME_NAMES[name])
                            for n, name in enumerate(sorted(FRAME_NAMES))) or "(?!)")]
    + [re.escape(tag) for tag in NOTICE_TAGS if not tag.startswith("<")]), re.I)
BLOCK_CLOSE = re.compile(r"</(%s)\s*>" % ("|".join(re.escape(name) for name in sorted(FRAME_NAMES)) or "(?!)"), re.I)
PASTE, TYPED, QUOTED = "pasted_content", "typed", "quoted"  # the paste tag's name, and two readings of _strip_blocks
PASTE_CLOSE = re.compile(r"</pasted_content>", re.I)
LINE_BREAKS = "\n\r\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029"  # where str.splitlines, which _keyword_line reads lines with, ends a line
ZERO_WIDTH = "\ufeff\u200b\u200c\u200d\u2060"  # characters with no width: read as blanks ahead of a tag
OPUS_ASK_SOURCES = (None, "user")  # the payload `source` values a plain ask may carry: absent, null or the owner
ROLE_WORDS = re.compile(r"[A-Za-z][\w\u2019'-]*")
NEGATIONS = {"not", "no", "never", "except", "without", "dont", "don't", "don\u2019t",
             "excluding", "exclude", "skip", "ignore", "instead", "rather", "besides", "minus"}
OVERRIDE_NEGATIONS = NEGATIONS | {"off"}  # the override ask also reads a request to turn an override off as a negation
# The owner's model name (guard.owner_names_model) has its own negations. They are not the Opus-grant NEGATIONS: a
# model word is negated only by a negation that stands in its own span, so "Instead use haiku" and "Skip the checks and
# run it on haiku" name it. "instead" and "rather" negate only as the pairs in MODEL_NEGATION_PAIRS, before the model.
MODEL_NEGATIONS = {"not", "no", "never", "except", "without", "dont", "don't", "don\u2019t", "excluding", "exclude",
                   "skip", "ignore", "minus", "besides", "stop"}
MODEL_NEGATION_PAIRS = {("instead", "of"), ("rather", "than")}  # negate only when they stand just before the model word
# A span of the model word's clause ends at one of these: a negation before it reaches no further ("Not sonnet but haiku").
MODEL_SPAN_BREAKS = {"and", "but"}
MODEL_CLAUSE_BREAK = re.compile(r"[.;,!?:\n\u2013\u2014]+")  # a negation reaches only to the end of its own clause
NEGATION_SPAN = 3  # a negation within this many words before or after a role word negates it
PLAIN_LIST = re.compile(r"(?:[\s,&]|\b(?:and|or|plus)\b)*", re.I)  # the only text that may join two role words
SPELLED_UNIT = r"h(?:ours?|rs?)|m(?:ins?|inutes?)"
ASK_LENGTH = re.compile(r"(?<![\w-])(\d+)(?:([mh])|\s?(%s))(?![\w-])" % SPELLED_UNIT, re.I)
# A decimal length (`0.5h`, `1.5 hours`) or a compound one (`1h30m`): no clear length.
UNCLEAR_LENGTH = re.compile(r"[.,]\d+(?:[mh]|\s?(?:{0}))(?![\w-])|\d(?:{0}|[mh])\d".format(SPELLED_UNIT), re.I)
# The plain override ask (grant_override_ask): the whole word (not `overrides`, `re-override` or `override.py`), a backtick
# code span (a fenced block, an unclosed fence, or an inline span; a lone backtick is no span), and a bare number.
OVERRIDE_WORD = re.compile(r"(?<![\w-])override(?![\w-]|\.\w)", re.I)
CODE_SPANS = re.compile(r"```.*?```|```.*|`[^`\n]+`", re.S)
BARE_NUMBER = re.compile(r"(\d+)(?![\w.,-])")
FIRED_TASK = re.compile(r"<system-reminder>\s*This task fired at ")  # a fired scheduled task's block
COMMAND_RECORDS = ("<local-command-caveat>", "<command-name>", "<command-message>", "<local-command-stdout>")
SEED_READ_MAX = 1 << 20  # bytes of the transcript the seed check reads, from the top
# Words the session or the harness wrote, never the owner (decision owner-override, The owner's words only). The header the
# harness puts on a child session's first prompt (a bandaid: a text prefix, the one copy; the hook input and the transcript
# hold no mark of it when the hook runs) and the loop wake-up's own frame.
SESSION_TEXT_FRAME = re.compile(r"(?:(?:Background|Task) \(from the session that started this one\)|# Autonomous loop\b)")
JUDGE_LABEL = "UserPromptSubmit"  # the label of the owner-word judges' judge-call lines (decision_watch.log_judge_call)
SCHEDULED_MIN = 20  # characters: a shorter prompt is too short to be a check-in's text, so it is never matched to one
UNATTENDED_ENV, UNATTENDED = "CLAUDE_CODE_SESSION_ATTENDED", "0"  # the harness sets it to 0 for a `claude -p` run: no owner types there
DEFAULT_ASK_LENGTH = ("2", "h")
HOLD_END_REPORT = "report"  # a hold's `end` value: it ends at the session's next report or the owner's next typed prompt
SCOPE_CONTEXT_PROMPTS, SCOPE_CONTEXT_CHARS = 10, 2000  # the newest earlier prompts the scope read sees, and the cut of each
OPUS_RULE = "agent-model-cap"  # the one rule a held model lifts, and only its spawn refusal
# The roles an Opus spawn can ask for: the agents/ roles and the built-in ones, less Plan, which runs Opus by standing
# grant (OPUS_STANDING_ROLES in hooks/guard_agent_spawn.py). Explore is not in it: an Explore on Opus is
# refused, and a model ask for explorers (MODEL_ROLES) or `override` lifts it (decision agent-model-cap).
OPUS_ROLES = ("builder", "reviewer", "test-author", "record-writer", "claude-code-guide",
              "general-purpose", "claude", "design-reviewer")
# The roles a plain ask or its scope read can name: OPUS_ROLES less `claude`, which in prose addresses the assistant.
ASK_ROLES = tuple(role for role in OPUS_ROLES if role != "claude")
# The roles a model ask can name: ASK_ROLES and Explore. A word names a role by its own name, its plural, or `explorer(s)`.
MODEL_ROLES = ASK_ROLES + ("Explore",)
ABOVE_SONNET = tuple(family for family in MODEL_FAMILIES if family not in ("haiku", "sonnet"))  # the models that need his typed grant
MODEL_ROLE_WORDS = {word: role for role in MODEL_ROLES for word in (role.lower(), role.lower() + "s")}
MODEL_ROLE_WORDS.update({"explorer": "Explore", "explorers": "Explore"})
FLOOR_RULE, ROLE_RULE = "agent-model-floor", "agent-role-model"
HOLD_ONLY_RULES = (FLOOR_RULE, ROLE_RULE)  # the rules take() reads a held model for; their refusals pass no spawn model, so it never lifts them
LOG_REASON_MAX = 300
ID_CHAR = r"[\w.-]"  # the characters of a session id, for a reader that finds one inside other text
SESSION_ID = re.compile(ID_CHAR + "{1,128}")  # the id names a file: no separator, no leading dot
ONCE_RULE, TIMED_RULE = "once-rule", "timed-rule"  # the file kinds of a scoped grant; an older reader does not know them
REFUSALS = ("deny", "ask")  # the guard.log decisions of a refusal (refuse() records one when no override lifts the act)
WAITS = ("wait",)  # the decision of a wait's own row (guard_load_brake.wait_for_cpu): read only when a rule is named, never by a plain `override`
FIRST_WORD_SOURCES = OPUS_ASK_SOURCES + ("system",)  # the payload `source` values the first-word route grants for: the owner's, and the system's blanket `override 15m`
WAIT_RULE = "load-brake"  # the rule whose CPU wait (guard_load_brake.wait_for_cpu) the owner lifts: no refusal stands behind it
LOG_TAIL_MAX = 1 << 18  # bytes of the guard.log tail the refusal read takes
FUTURE_SLACK = timedelta(seconds=60)  # a log stamp this far ahead of the prompt's clock still counts as recent
RULE_TOKEN = re.compile(r"[A-Za-z][\w.-]*")  # a word that may name a rule
HYPHENATED = re.compile(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)+")  # the shape of every guard rule id
_claimed_here = set()  # the claim markers this process created, so a repeat refusal of the rule in one call is told from an old claim
LIFTED = "override"  # the log decision of a lifted act
UNREAD = "override-unread"  # the log decision when an override file cannot be read
OPUS_LIFTED = "opus-override"  # the log decision of an Opus spawn an Opus override lifted
OPUS_UNREAD = "opus-unread"  # the log decision when an Opus override file cannot be read
STEP_LIFTED = "step-grant"  # the log decision of an Opus spawn a grant on the lane's roadmap step lifted
STEP_UNREAD = "step-grant-unread"  # the log decision when a step record that names the lane cannot be read
SERVICE = "in-service"  # the log decision of an act an in service grant lifted
SERVICE_UNREAD = "in-service-unread"  # the log decision when an in service file cannot be read
LIFTS = (LIFTED, OPUS_LIFTED, STEP_LIFTED, SERVICE)  # the take() results that let the act through
HOOKS_DIR = os.path.dirname(os.path.realpath(__file__))  # where the hook scripts live
SERVICE_KIND, SERVICE_FOLDER = "service", "service"  # an in service file's kind, and its folder under state/override/
# Names no in service grant may take: the rules and hooks that guard the session's own state or write and end the grants.
# The pre-compact handoff family goes in by hook file and by rule id, so a grant for guard.py never lifts its rules.
FROZEN_RULE = "frozen-path"  # its refusal is lifted only by a grant scoped to it that the owner typed in the session (_take_override)
SERVICE_NEVER = ("frozen-path", "load-brake", "guard-crash", "swlshiv_precompaction.py", "precompact_handoff.py", "reread_check.py", "local_time.py",
                 "rm_prompt_answer.py", "compaction-audit", "handoff-checked-stamp", "handoff-item-desc", "handoff-ruling-home",  # glossary-ok: the rule's fixed id, listed so the in service veto matches it
                 "handoff-shell-write", "handoff-sections", "handoff-too-big", "handoff-unread", "handoff-plan-unread",
                 "agent-handoff-brief",
                 "handoff-lost-ask")
SERVICE_NAME = re.compile(r"[A-Za-z0-9][\w.-]*")  # a name that may be a file name under service/: no separator
SERVICE_LINE = re.compile(r"in\s+service(?:\s+(off|here))?(?:\s+(\S+))?", re.I)  # `in service [off|here] [<name>]`
BRAKE_MODES = ("light", "normal", "turbo")  # the load brake's modes (decision machine-load-brake, the modes): the one list
BRAKE_LINE = re.compile(r"brake\s+(light|normal|turbo)(?:\s+([1-9]\d*)([mh]))?", re.I)  # `brake <mode> [<n>h|<n>m]`
LANE_ENV, LANE_ENV_PREFIX, LANE_PREFIX = "CLAUDE_CODE_REMOTE_SESSION_ID", "cse_", "session_"
_step_read = None  # the step id the last take() read for its step decision, for the log line
# What a refusal prints so the owner can copy the word that lifts it (step c80). The line names the
# typed word and never the refused target. A model or an agent only offers the line; text from an
# agent grants nothing, because the grant file lives in frozen state.
NO_OVERRIDE = "No override lifts this refusal."
# For a refusal that a grant of its own rule does not cover (take's blanket_only).
BLANKET_OFFER = "To allow this act, type `override 15m`: a grant of this rule alone does not cover it."


def offer(rule, spawn_role=None, agent_id=None, spawn_model=None):
    """The line an owner types to lift a refusal of this rule: it names the rule, so the grant covers that rule and
    nothing else (a scoped grant). It lifts the next refusal of the rule, for the session's own call or an agent's, so
    the line is the same for both and `agent_id` is accepted only so a caller may pass it. For the model ceiling's
    refusal of a spawn above its role's model, the line also offers the owner's own words that name the model for this
    work. `spawn_model` is accepted the same way; the line is the same for every model."""
    word = "override " + rule
    if rule == WAIT_RULE:
        return "To allow this act, type `%s`: it lifts the next refusal or hold of this rule, once." % word
    if rule == OPUS_RULE and spawn_role is not None:
        return ("The owner lifts this by naming the model for this work in his own words, or by typing `%s` for this "
                "one act." % word)
    return "To allow this act, type `%s`: it lifts the next refusal of this rule, once." % word


def now():
    """The clock of the prompt hook (LOCAL_TIME_NOW in tests), so grant and take agree."""
    import local_time
    return local_time.clock()


def _path(session_id, *folder):
    """The session's override file, or with folder "opus" its Opus override file. None when the id
    cannot name a file."""
    if not isinstance(session_id, str) or not SESSION_ID.fullmatch(session_id) or session_id[0] == ".":
        return None
    return os.path.join(config_dir(), "state", "override", *folder, session_id + ".json")


def _write(path, data):
    """Write an override file whole: a new file always replaces the old, unread."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    scratch = "%s.%s.tmp" % (path, uuid.uuid4().hex)
    with open(scratch, "w", encoding="utf-8") as handle:
        json.dump(data, handle)
    import file_lock  # lazy: only a write reaches here
    file_lock.replace_file(scratch, path)


def _length_end(at, number, unit):
    """The instant a length of `number` units (`h` hours, anything else minutes) ends, from `at`."""
    number = int(number)
    return at + (timedelta(hours=number) if unit and unit.lower() == "h" else timedelta(minutes=number))


_relaying = False  # True while the words of a relay or of a `system` source are granted: the file then says that he did not type them here


def _write_override(session_id, path, kind, until, rule=None):
    """Write the session's override file whole: the one home of its shape, for the keyword grant and the plain ask.
    Clears old claim markers first. With `rule` the grant is scoped: the file kind is ONCE_RULE or TIMED_RULE with a `rule`
    field, which an older reader does not know and so fails closed. Returns (kind, until), or (kind, until, rule).
    Kind SERVICE_KIND is an in service grant (decision in-service): `rule` is the name it takes, `until` is None (it ends on
    an `in service off` prompt only), `path` is that name's file under service/, and `session_id` is the one session a `here` grant
    covers, or None for every session. Returns (kind, None, name)."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    _sweep_claims(os.path.dirname(path))
    body = {"kind": kind, "id": uuid.uuid4().hex}  # the id gives each override its own claim marker
    if _relaying:
        body["untyped"] = True
    if kind == SERVICE_KIND:
        body.update(name=rule, **({"session": session_id} if session_id else {}))
        _write(path, body)
        return kind, None, rule
    body["until"] = until.astimezone(timezone.utc).isoformat()
    if rule:
        body.update(kind=ONCE_RULE if kind == "once" else TIMED_RULE, rule=rule)
    _write(path, body)
    return (kind, until, rule) if rule else (kind, until)


def _lint_module(name):
    """The lint/ module `name`, imported on demand from where guard_core.lint_dir() says lint/ is."""
    import importlib
    from guard_core import lint_dir  # lazy: the one home of where lint/ is
    lint = lint_dir()
    if lint not in sys.path:
        sys.path.insert(0, lint)
    return importlib.import_module(name)


def _log_reader():
    """lint/guard_log_report.py, imported on demand: the one reader of guard.log lines."""
    return _lint_module("guard_log_report")


def _refusal_rows(session_id, at, decisions=REFUSALS, window=ONCE_WINDOW):
    """(rule, by_agent) of each row of a decision in `decisions` this session's guard.log holds within `window` before `at`
    (None: any age within the log's tail, the last 256 KiB; the FUTURE_SLACK bound still holds),
    newest first, each pair once. The decisions are the refusals' unless a caller adds the wait's. `by_agent` is true when
    the line's seventh field names an agent (guard_core.log_line). Each line is read by guard_log_report.parse_line, the one
    reader. It reads the log's tail. A log that cannot be read, or a line that is no
    refusal of this session, adds nothing."""
    found = []
    for row in _log_rows(session_id):
        if row.decision not in decisions:
            continue
        pair = (row.rule, bool(row.agent))
        if pair in found:
            continue
        if row.at is not None and -FUTURE_SLACK <= at - row.at and (window is None or at - row.at <= window):
            found.append(pair)
    return found


def agent_lifted(session_id, agent_id, rule, matched):
    """True when this session's guard.log holds, in its tail, an override lift of `rule` on exactly `matched` by the agent
    `agent_id`. No age limit: an agent id names one run. A text the log would cut is never matched, since two such texts
    can read the same."""
    from guard_core import LOG_MAX_MATCHED, log_cut, session_log_field  # lazy: guard_core imports this module lazily too
    if not agent_id or log_cut(matched, LOG_MAX_MATCHED) != matched:
        return False
    agent = session_log_field(agent_id)
    return any(row.decision == LIFTED and row.rule == rule and row.agent == agent and row.matched == matched
               for row in _log_rows(session_id))


def _log_rows(session_id):
    """The readable rows of this session in the guard.log tail (LOG_TAIL_MAX), newest first. A log or a reader that
    cannot be read gives none."""
    path = os.path.join(config_dir(), "guard.log")
    try:
        with open(path, "rb") as handle:
            size = handle.seek(0, os.SEEK_END)
            handle.seek(max(0, size - LOG_TAIL_MAX))
            text = handle.read().decode("utf-8", "replace")
    except OSError:
        return []
    try:
        reader = _log_reader()
    except Exception as e:
        # No reader, no refusal found: the typed word binds to nothing. The line tells the owner why. A stderr that cannot
        # take it (closed, broken pipe) must not turn this read into a crash.
        try:
            print("override: refusal reader: %s: %s" % (type(e).__name__, " ".join(str(e).split())[:120]), file=sys.stderr)
        except (OSError, ValueError):
            pass
        return []
    rows = map(reader.parse_line, reversed(text.split("\n")))
    return [row for row in rows if row is not None and row.session == session_id]


def _recent_refusals(session_id, at):
    """The rules this session's guard.log holds a refusal of within ONCE_WINDOW before `at`, newest first, each once, whoever
    made the call (_refusal_rows)."""
    rules = []
    for rule, _ in _refusal_rows(session_id, at):
        if rule not in rules:
            rules.append(rule)
    return rules


def _recent_refusal(session_id, at, rule=None, window=ONCE_WINDOW):
    """The rule a typed `override` binds to, or with `rule` that rule as the log spells it, else None. The one home of the
    choice of refusal (owner, "the targeted bypass of the specific blocker im encountering"): with `rule` named, a refusal
    of it by the session or by an agent. With none named, the newest refusal made by the session's own calls, else the
    newest made by an agent, else None. A rule named also binds to the rule's own `wait` row (WAITS), which a lint writes while
    the CPU holds it: the owner's `override load-brake` is typed in answer to that wait, with no refusal behind it. `window` is how far back the
    named rule's row may sit (None: any age within the log's tail, the last 256 KiB); the unnamed choice always reads ONCE_WINDOW."""
    if rule is not None:
        rows = _refusal_rows(session_id, at, REFUSALS + WAITS, window)
        return next((r for r, _ in rows if r.lower() == rule.lower()), None)
    rows = _refusal_rows(session_id, at)
    return next((r for r, by_agent in rows if not by_agent), rows[0][0] if rows else None)


def _scoped_form(reason):
    """(word, number, unit, shaped) when the rest of an `override` prompt is `<word>` or `<word> <n>[m|h]`, a word that
    may name a rule: `shaped` is true for a hyphenated id, which is no one-word reason. Else None."""
    parts = reason.split(" ")
    if len(parts) not in (1, 2) or not RULE_TOKEN.fullmatch(parts[0]) or parts[0].lower() == "off":
        return None
    number = unit = None
    if len(parts) == 2:
        length = WORD.fullmatch(parts[1])
        if not length or length.group(1):
            return None
        number, unit = length.group(2), length.group(3)
    return parts[0], number, unit, HYPHENATED.fullmatch(parts[0]) is not None


def _write_once(session_id, path, at):
    """The one-act override for a prompt with no rule id: bound to the rule _recent_refusal picks when the log holds a
    refusal, else the blanket one-act override. Returns what _write_override returns."""
    return _write_override(session_id, path, "once", at + ONCE_WINDOW, _recent_refusal(session_id, at))


def opus_role(word):
    """The role a word names, singular or plural, from OPUS_ROLES, else None."""
    word = word.lower()
    for role in OPUS_ROLES:
        if word in (role, role + "s"):
            return role
    return None


def _write_opus(session_id, path, at, length, role, said, model, end=None, log=True, timing=""):
    """Write the held model's pass file for `length` = (number, unit) from `at` and log it: the one home of the file's shape,
    for grant_model_ask. `role` is None, one role, or a sorted list of 2 or more roles. `said` is the owner's words, for
    the file and the log; `log` False writes the file and no log line. The file keeps `model`, `at`, `said` and, for an ask
    with no length of its own, `end` "report": the hold then ends at the session's next report, at the owner's next typed
    prompt after the one that named it, or at `until`, whichever comes first. `timing` ends the log line's detail, after the owner's words (the log cuts the field at its end, so the
    words stay first): the durations of the model call that read the ask (call_judge.AskedModel), or "" for none. Returns ("opus" or "model", until, role, end, model)."""
    number, unit = length
    until = _length_end(at, number, unit)
    ends = until.astimezone(timezone.utc).isoformat()
    body = {"kind": "opus", "until": ends, "role": role, "model": model, "at": at.astimezone(timezone.utc).isoformat(),
            "said": " ".join((said or "").split())}
    if end:
        body["end"] = end
    _write(path, body)
    result = ("opus" if model == "opus" else "model", until, role, end, model)
    if not log:
        return result
    detail = "model %s, %s until %s" % (model, ", ".join(role) if isinstance(role, list) else role or "every role", ends)
    if end:
        detail += " (or the next report)"
    if said:
        detail += ": " + said[:LOG_REASON_MAX].encode("utf-8", "replace").decode("utf-8")
    _log(session_id, "opus-grant", "%s %s" % (detail, timing) if timing else detail)
    return result


def _strip_blocks(prompt, marker="[pasted text]"):
    """The prompt with each pasted or machine-tag block replaced by `marker`: that text is not the owner's words. A body may hold
    any tag, so one text can have several readings. The scan keeps each reading that is still possible, and hides a stretch when
    one of them puts it inside a block.
    A frame opens at a tag that opens a line or follows a frame's closing tag, or at a bracket line. Inside it, each closing tag of
    its name is its end or its text; it is text only when a later one is the end. A frame with no closing tag runs to the end.
    A paste ends at its next closing tag, or runs to the end. Only a paste tag with attributes that opens a line is surely a
    paste. Read as text, it opens the way only for a frame that has a closing tag: a paste may quote an unclosed frame.
    A tag inside a sentence, a bare paste tag too, is a mention: it hides the text up to the last closing tag of its name ahead of
    the next frame or paste, and nothing when there is none.
    Limits: a frame that lost its own closing tag, with one in its body or in a later frame's, reads as a closed frame and then
    the owner's words. So does a frame that opens inside a line. Cost: linear in the prompt's length."""
    opens = list(BLOCK_OPEN.finditer(prompt))
    if not opens:
        return prompt
    closes, close_ends = {PASTE: [hit.span() for hit in PASTE_CLOSE.finditer(prompt)]}, set()  # per name, its closing tags
    for hit in BLOCK_CLOSE.finditer(prompt):
        closes.setdefault(hit.group(1).lower(), []).append(hit.span())
        close_ends.add(hit.end())

    def leads(start):
        """True when the tag at `start` opens a line or follows a frame's closing tag, past blanks."""
        while start and prompt[start - 1] not in LINE_BREAKS and (prompt[start - 1].isspace() or prompt[start - 1] in ZERO_WIDTH):
            start -= 1
        return start == 0 or prompt[start - 1] in LINE_BREAKS or start in close_ends

    # The tags in order, as (start, end, kind, name). A mention's end is where the text it hides ends.
    tags, ahead = [], len(prompt)  # `ahead` is the start of the next frame or paste
    for hit in reversed(opens):
        start, lead, paste = hit.start(), leads(hit.start()), bool(hit.group("pasted"))
        attributes = prompt[hit.end():hit.end() + 1].isspace()
        name = PASTE if paste else hit.group(hit.lastgroup).lower() if hit.lastgroup else ""  # "" is a bracket line
        spans = closes.get(name, [])
        if lead or (paste and attributes):
            tags.append((start, hit.end(), "frame" if not paste else "paste" if lead and attributes else "maybe paste", name))
            ahead = start
        else:
            at = bisect.bisect_left(spans, (ahead,)) - 1
            if at >= 0 and spans[at][0] > start:
                tags.append((start, spans[at][1], "mention", name))
    tags += [(start, end, "close", name) for name, spans in closes.items() for start, end in spans]
    tags.sort()
    last_close = {name: spans[-1][0] for name, spans in closes.items() if spans}
    # A reading is TYPED (outside every block), QUOTED (the same, had a sure paste been text), or (name, owes): inside that
    # block, where `owes` says that it stands only while a closing tag of its name is still to come.
    out, done, readings, mention = [], 0, {TYPED}, 0
    for start, end, kind, name in tags:
        if start < mention and kind == "close":  # the text of a mention, which reaches no frame and no paste
            continue
        inside = any(type(reading) is tuple for reading in readings)
        if kind == "mention":
            if not inside and start >= mention:
                out += [prompt[done:start], marker]
                done = mention = end
            continue
        if kind == "close":
            held = {reading for reading in readings if type(reading) is tuple and reading[0] == name}
            if not held:
                continue
            readings = (readings - held) | {TYPED}
            if name != PASTE and last_close[name] > start:
                readings.add((name, True))
        else:
            if TYPED in readings:
                readings = readings - {TYPED} | {(name, False)} | (
                    {QUOTED} if kind == "paste" else {TYPED} if kind == "maybe paste" else set())
            if QUOTED in readings and kind == "frame" and last_close.get(name, -1) > start:
                readings = readings - {QUOTED} | {(name, True)}
        now_inside = any(type(reading) is tuple for reading in readings)
        if now_inside and not inside:
            out += [prompt[done:start], marker]
        if inside or now_inside:
            done = end if not now_inside else len(prompt)
    return "".join(out) + prompt[done:]


def model_mentions(text, family):
    """(named, negated) for the whole words of `text` that hold the model family `family` (also inside claude-haiku-4-5 and
    haiku-4.5), read after the pasted and machine blocks are cut (_strip_blocks): `named` is true for a mention no negation
    reaches, `negated` for one a negation reaches. A mention is negated when, between it and the start of its clause
    (MODEL_CLAUSE_BREAK) or the nearest word of MODEL_SPAN_BREAKS before it, stands a word of MODEL_NEGATIONS or one ending
    n't; a pair of MODEL_NEGATION_PAIRS negates only when it stands just before the mention. So "Not sonnet but haiku",
    "Instead use haiku" and "Skip the checks and run it on haiku" name haiku, and "don't use haiku" negates it. The one
    reader of that reach: guard.owner_names_model (a turn that negates any mention names nothing) and the end of a held
    model (_negates: _turn_negates_hold, grant_model_ask)."""
    mention = re.compile(r"(?<![A-Za-z])%s(?![A-Za-z])" % re.escape(family), re.I)
    named = negated = False
    for clause in MODEL_CLAUSE_BREAK.split(_strip_blocks(text or "")):
        words = [w.lower() for w in ROLE_WORDS.findall(clause)]
        for at, word in enumerate(words):
            if not mention.search(word):
                continue
            hit = tuple(words[max(at - 2, 0):at]) in MODEL_NEGATION_PAIRS
            for i in range(at - 1, -1, -1):
                if hit or words[i] in MODEL_SPAN_BREAKS:
                    break
                hit = words[i] in MODEL_NEGATIONS or words[i].endswith(("n't", "n\u2019t"))
            named, negated = named or not hit, negated or hit
    return named, negated


def _negates(text, family):
    """True when `text` mentions the model `family` and every mention is negated (model_mentions): no un-negated mention
    is left to name it. "Do not use opus" negates it; "Don't use opus for the audit, use opus for the builders" does not."""
    named, negated = model_mentions(text, family)
    return negated and not named


SENTENCE_BREAK = re.compile(r"[;!?\n]+|\.(?=\s|$)")  # the end of a sentence, as the owner types it


def _names_two_models(text):
    """True when one sentence of `text` names two models of MODEL_FAMILIES and no negation reaches either ("just use sonnet
    agents throughout or even opus"): he gave no one model, so grant_model_ask holds nothing and the agents run their role's
    model (decision agent-model-cap). "use sonnet, not opus" negates Opus, so it names one model. A mention in
    another sentence ("use sonnet. The opus run was fine.") counts for nothing."""
    return any(sum(model_mentions(sentence, family)[0] for family in MODEL_FAMILIES) > 1
               for sentence in SENTENCE_BREAK.split(text))


def _strip_quotes(text):
    """`text` less the reply quotes (REPLY_QUOTES): what he pasted back from Claude's own report is not his words."""
    return REPLY_QUOTES.sub(" ", text)


def _names_models(text):
    """The set of model families (MODEL_FAMILIES) the whole words of `text` name, lower case."""
    return {m.group(1).lower() for m in MODEL_WORD.finditer(text)}


def _family(model):
    """The family a model name holds (`claude-sonnet-5-5` is `sonnet`), the highest when it holds more than one, else
    None. The one reader of a model name here; hooks/guard_agent_spawn.py role_model_rank ranks the same names."""
    value = str(model or "").lower()
    return next((word for word in reversed(MODEL_FAMILIES) if word in value), None)


def _ask_lengths(text, bare=None):
    """The lengths in a plain ask `text` as (number, unit letter) pairs, plus `bare` (a pair) when given, or None when
    they are unclear: two or more, a decimal or a compound length. The one length check of the plain asks."""
    found = [(m.group(1), (m.group(2) or m.group(3))[0]) for m in ASK_LENGTH.finditer(text)]
    if bare:
        found.append(bare)
    if len(found) > 1 or UNCLEAR_LENGTH.search(text):
        return None
    return found


def _near_negation(names, at, negations):
    """True when a word of `negations` stands within NEGATION_SPAN words before or after the word at names[at]. The one
    negation check of the plain asks."""
    near = names[max(0, at - NEGATION_SPAN):at] + names[at + 1:at + 1 + NEGATION_SPAN]
    return bool(negations & {w.lower() for w in near})


def model_role(word):
    """The role a word names, singular or plural, from MODEL_ROLES (MODEL_ROLE_WORDS), else None."""
    return MODEL_ROLE_WORDS.get(word.lower())


def _ask_scope(text, resolve=model_role, allowed=MODEL_ROLES):
    """(length, roles) a plain ask names, or None when the words are unclear: two lengths, a decimal or compound
    length, a role with a negation within NEGATION_SPAN words before or after it, or two role words joined by
    anything but a plain list (PLAIN_LIST). `roles` is the sorted list of the roles it names, empty when it names
    none. A role word is `resolve`d and must be in `allowed`: the model ask reads MODEL_ROLES."""
    lengths = _ask_lengths(text)
    if lengths is None:
        return None
    matches = list(ROLE_WORDS.finditer(text))
    words = [m.group() for m in matches]
    roles, last_end = set(), None
    for at, word in enumerate(words):
        role = resolve(word)
        if role not in allowed:
            continue
        if _near_negation(words, at, NEGATIONS):
            return None
        if last_end is not None and not PLAIN_LIST.fullmatch(text, last_end, matches[at].start()):
            return None
        roles.add(role)
        last_end = matches[at].end()
    return (lengths[0] if lengths else DEFAULT_ASK_LENGTH), sorted(roles)


def _file_role(roles):
    """The file's `role` value for a list of roles: None for none, the role for one, else the sorted list."""
    roles = sorted(set(roles))
    return None if not roles else roles[0] if len(roles) == 1 else roles


def _transcript_module():
    """lint/_transcript.py, imported on demand: the one home of what a transcript record and an app block are."""
    from guard_core import lint_dir  # lazy: the one home of where lint/ is
    lint = lint_dir()
    if lint not in sys.path:
        sys.path.insert(0, lint)
    import _transcript
    return _transcript


def _text_of(rec):
    """The owner text of one transcript record (lint/_transcript.py owner_text), or None. The text is what follows the
    app blocks at its start (_typed), the same words _typed gives for the prompt that the record holds."""
    return _transcript_module().owner_text(rec, NOTICE_TAGS, app_notes=FIRED_TASK)


def _typed(prompt):
    """The prompt less the app blocks at its start (lint/_transcript.py typed_after_notes, which strips none when the rest holds a
    block's closing tag): the desktop app puts a block, or a chain of blocks one newline apart, ahead of the owner's typed
    words, and those words are the owner's as if no app block were there. A fired task's block stays. A frame after the blocks (NOTICE_FRAMES: <side-sessions-event>, <ci-monitor-event>,
    a peer message) is no typed word: it stays, and the callers' notice checks refuse it.
    The prompt as given when it is no string or the helper cannot load: a plain `override 15m` still grants."""
    if not isinstance(prompt, str):
        return prompt
    try:
        return _transcript_module().typed_after_notes(prompt, FIRED_TASK)
    except (ImportError, AttributeError):  # a missing or older helper
        return prompt


def _tail_prompts(transcript):
    """[(offset, record)] for each owner prompt record in the last SEED_READ_MAX bytes, in order. Attachment, assistant
    and other non-prompt records are left out. Cost: one open, one read of that tail."""
    return _tail_scan(transcript)[0]


def _tail_scan(transcript, titles=None, checkins=None, records=None):
    """(_tail_prompts' list, offset of the last user or assistant record in the same tail, or None). One open and one read
    give both: a caller that must know whether a conversation record follows a prompt's record (hooks/local_time.py
    is_harness_prompt) needs no second read. Attachment, queue-operation and hook records are not conversation records.
    A `titles` list takes each custom title of the same tail, oldest first (hooks/title_status.py). A `checkins` list
    takes the text of each check-in that the same tail sets (_checkin_texts). A `records` list takes each record of the
    tail, oldest first (hooks/title_status.py)."""
    if not isinstance(transcript, str):  # no transcript_path in the payload; an int would open a descriptor
        return [], None
    try:
        with open(transcript, "rb") as handle:
            handle.seek(0, os.SEEK_END)
            at = max(0, handle.tell() - SEED_READ_MAX)
            handle.seek(at)
            lines = handle.read().splitlines(True)
    except OSError:
        return [], None
    found, last = [], None
    for line in lines:
        try:
            rec = json.loads(line)
        except ValueError:
            rec = None
        if isinstance(rec, dict):
            if rec.get("type") in ("user", "assistant"):
                last = at
            if records is not None:
                records.append(rec)
            if _text_of(rec) is not None:
                found.append((at, rec))
            if checkins is not None:
                checkins.extend(_checkin_texts(rec))
            if titles is not None:
                import title_status  # the one home of the records that set a title
                title = title_status.title_in(rec)
                if title is not None:
                    titles.append(title)
        at += len(line)
    return found, last


def _owner_text(rec, typed=True):
    """The words of a record that is an owner's typed turn, else None: the one test for the seed check and the scope
    context. Not an isMeta record, a compaction summary, a promptSource "system" record, a record whose origin kind is
    not human, a command record (`/effort`) or a fired scheduled task's block. With `typed`, a record whose
    `turnOrigin` is neither absent nor "human" is not his either: a session's seed brief (host_synthetic, sdk) is the
    session that started it speaking. The seed check passes typed False so it still finds that first turn."""
    if not isinstance(rec, dict) or rec.get("isMeta") or rec.get("isCompactSummary") or rec.get("promptSource") == "system":
        return None
    if typed and rec.get("turnOrigin") not in (None, "human"):
        return None
    origin = rec.get("origin")
    if isinstance(origin, dict) and origin.get("kind", "human") != "human":
        return None
    text = _text_of(rec)
    if text is None or text.lstrip().startswith(COMMAND_RECORDS) or FIRED_TASK.search(text):
        return None
    return text


def latest_owner_text(transcript):
    """The words of the owner's last typed turn in the transcript at path `transcript`, or None: no path, an unreadable or
    empty transcript, or no owner turn in it. The one reader of the last turn for a guard that lets the owner's own word
    through (hooks/guard_lane_start.py owner_names_model). Reads backward from the end in SEED_READ_MAX chunks and stops at the first
    owner turn, so the latest turn is found however far back it sits. Cost, on demand: one open and one chunk read (at
    most 1 MiB) when the turn is in the last MiB, one more chunk per MiB of reply after it, and the whole file once when
    it holds no owner turn."""
    for rec in _records_backward(transcript):
        text = _owner_text(rec)
        if text is not None:
            return text
    return None


def _records_backward(transcript, only=None):
    """Each JSON record of the transcript at path `transcript`, last first, read in SEED_READ_MAX chunks from the end
    and only as far as the caller goes: the one backward reader (the owner's last turn, the report after a hold). A
    missing or unreadable file, or no path, yields nothing. `only` is a compiled bytes pattern: a line that does not
    match it is skipped unparsed, so a caller that wants one kind of record pays no parse for the rest."""
    if not isinstance(transcript, str):  # no transcript_path in the payload; an int would open a descriptor
        return
    try:
        with open(transcript, "rb") as handle:
            end, carry = handle.seek(0, os.SEEK_END), b""
            while end > 0:
                start = max(0, end - SEED_READ_MAX)
                handle.seek(start)
                lines = (handle.read(end - start) + carry).split(b"\n")
                # lines[0] may be a cut line: it joins the next chunk back
                carry, body = (lines[0], lines[1:]) if start else (b"", lines)
                for line in reversed(body):
                    if only is not None and not only.search(line):
                        continue
                    try:
                        yield json.loads(line)
                    except ValueError:
                        continue
                end = start
    except OSError:
        return


def _own_record(found, prompt):
    """Offset of the prompt's own record among `found` (_tail_prompts): the last owner prompt record whose text equals
    the prompt, or None."""
    own = [at for at, rec in found if _text_of(rec).strip() == prompt.strip()]
    return own[-1] if own else None


def _seed_record(transcript, found, prompt):
    """Offset of the first owner turn (_owner_text) in the transcript at path `transcript` other than the prompt's own
    record (_own_record in `found`, the _tail_prompts read), else None. In a cloud session it is the seed brief. Cost:
    one open, lines read from the top until the first owner turn, at most SEED_READ_MAX bytes."""
    if not isinstance(transcript, str):
        return None
    own = _own_record(found, prompt)
    try:
        with open(transcript, "rb") as handle:
            while handle.tell() < SEED_READ_MAX:
                at = handle.tell()
                line = handle.readline(SEED_READ_MAX)
                if not line:
                    return None
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if at != own and _owner_text(rec, typed=False) is not None:
                    return at
    except OSError:
        pass
    return None


def _seed_turn(found, prompt):
    """True when the prompt's own record among `found` (_own_record) has a turnOrigin that is neither absent nor "human": a
    session's seed brief (host_synthetic, sdk), in a local session as in a cloud one. No own record is no seed turn."""
    at = _own_record(found, prompt)
    rec = next((r for pos, r in found if pos == at), None) if at is not None else None
    return isinstance(rec, dict) and rec.get("turnOrigin") not in (None, "human")


def _system_prompt_last(found, prompt):
    """True when the last owner prompt record of `found` is the prompt itself with promptSource "system": a timed
    check-in or other harness turn."""
    return bool(found) and found[-1][1].get("promptSource") == "system" and _text_of(found[-1][1]).strip() == prompt.strip()


def _context_prompts(found, prompt, seed=None):
    """The owner's earlier typed prompts for the scope read, oldest first: the records of `found` before the prompt's own
    record that pass _owner_text, less the record at offset `seed` (a cloud session's seed brief, _seed_record), each
    through _strip_blocks and cut to SCOPE_CONTEXT_CHARS, the newest SCOPE_CONTEXT_PROMPTS of them. The ask's own
    words, agent text, notices, pasted content and the seed brief never reach it."""
    own = _own_record(found, prompt)
    texts = []
    for at, rec in found:
        text = _owner_text(rec) if (own is None or at < own) and at != seed else None
        text = _strip_blocks(text).strip() if text is not None else ""
        if text:
            texts.append(text[:SCOPE_CONTEXT_CHARS])
    return texts[-SCOPE_CONTEXT_PROMPTS:]


def _scoped_roles(scope_judge, text, context):
    """The roles the scope read names from `context`, sorted, each one of ASK_ROLES; empty (every role) when the read
    raises, answers anything but a list of strings, or names no role of ASK_ROLES. The read only narrows the grant."""
    try:
        named = scope_judge(text, context)
    except Exception as exc:
        print("override: scope read grants every role: %s" % " ".join(str(exc).split()), file=sys.stderr)
        return []
    if not isinstance(named, (list, tuple)):
        return []
    return sorted({w.strip().lower() for w in named if isinstance(w, str)} & set(ASK_ROLES))


def _logged(judge, session_id):
    """`judge` (a call_judge function) bound to write its judge-call line for `session_id`. A judge that takes no `log_as`
    (one a caller swapped in on call_judge) is returned as it is: its call writes no line."""
    try:
        takes = "log_as" in inspect.signature(judge).parameters
    except (TypeError, ValueError):
        takes = False
    return functools.partial(judge, log_as=(JUDGE_LABEL, session_id)) if takes else judge


def _checkin_texts(rec):
    """The text, whitespace folded, of each check-in that the assistant record `rec` sets (CHECKIN_TEXT_FIELDS)."""
    message = rec.get("message") if rec.get("type") == "assistant" else None
    content = message.get("content") if isinstance(message, dict) else None
    for block in content if isinstance(content, list) else ():
        if isinstance(block, dict) and block.get("type") == "tool_use":
            field = CHECKIN_TEXT_FIELDS.get(block.get("name"))
            given = block.get("input")
            said = given.get(field) if field and isinstance(given, dict) else None
            if isinstance(said, str):
                yield " ".join(said.split())


def is_checkin_text(prompt, texts):
    """True when the prompt, whitespace folded and at least SCHEDULED_MIN long, equals one of `texts` (_checkin_texts)."""
    text = " ".join(_typed(prompt).split())
    return len(text) >= SCHEDULED_MIN and text in texts


def session_wrote(prompt, transcript):
    """True when the prompt is words a session or the harness wrote, never the owner's typed turn: it grants nothing. The
    prompt's own transcript record is not on disk when the hook runs (measured, Claude Code 2.1.345), and the payload holds
    no source, so the record's isMeta, promptSource and wakeupSource cannot decide. What is on disk is the text the session
    scheduled: the text of an earlier CronCreate, ScheduleWakeup or send_later call (CHECKIN_TEXT_FIELDS), which a fire
    is assumed to hand back unchanged (not measured). Three tests, the cheap ones first: (1) a `claude -p` run (env UNATTENDED_ENV is 0, outside a cloud lane, whose
    env is unmeasured); (2) a child session's header or the loop frame (SESSION_TEXT_FRAME); (3) a prompt, whitespace
    folded, at least SCHEDULED_MIN long, that equals one such text. Test 3 reads the transcript backward through
    _records_backward, which parses only a line that names one of those tools, and stops at the first match: it reaches a
    check-in set long before (a bound of the last MiB missed 9 of 100 in a count over 250 transcripts). Unknown (no path, an
    unreadable file, no match) is False: the owner's words are not refused for a read that could not run."""
    if not isinstance(prompt, str):
        return False
    if os.environ.get(UNATTENDED_ENV) == UNATTENDED and not os.environ.get(LANE_ENV):
        return True
    text = " ".join(_typed(prompt).split())
    if SESSION_TEXT_FRAME.match(text):
        return True
    if len(text) < SCHEDULED_MIN or not CHECKIN_TEXT_FIELDS:
        return False
    named = re.compile(b"|".join(b'"' + re.escape(t.encode()) + b'"' for t in CHECKIN_TEXT_FIELDS))
    return any(is_checkin_text(prompt, _checkin_texts(rec)) for rec in _records_backward(transcript, only=named))


def _owner_ask(prompt, source, transcript, wanted, strip_quotes=False):
    """The gates of the plain asks (grant_model_ask, grant_override_ask), the one home. Returns (text, found, seed) for a
    prompt that may go to a judge, else None. `text` is the prompt less its pasted and notice blocks. `found` is the
    tail read (_tail_prompts). `seed` is a cloud session's seed record offset, else None. `wanted(text)` is the route's
    own test of the words, run before the transcript is read. None for: a non-string, a `source` outside
    OPUS_ASK_SOURCES, a missing NOTICE_TAGS, a prompt that starts with a notice, a fired-task block, words the route
    does not want, a prompt whose own record is last in the transcript with promptSource "system", and in a cloud
    session (env LANE_ENV set) a prompt with no earlier owner turn (the seed prompt). With `strip_quotes`, the reply
    quotes (_strip_quotes) are cut from `text` too, before `wanted` reads it and before any judge sees it."""
    if not isinstance(prompt, str) or source not in OPUS_ASK_SOURCES:
        return None
    if not NOTICE_TAGS or prompt.lstrip().startswith(NOTICE_TAGS) or FIRED_TASK.search(prompt):
        return None  # a stored task, a notice or no tag list: not typed words
    text = _strip_blocks(prompt)
    if strip_quotes:
        text = _strip_quotes(text)
    if not wanted(text):
        return None
    if session_wrote(prompt, transcript):
        return None
    found = _tail_prompts(transcript)
    if _system_prompt_last(found, prompt):
        return None
    seed = _seed_record(transcript, found, prompt) if os.environ.get(LANE_ENV) else None
    if os.environ.get(LANE_ENV) and seed is None:
        return None
    return text, found, seed


def _model_wanted(text):
    """True when the model ask may go to its judge on its words alone: a whole model word, Opus and Fable included. A whole
    word `override` outside code spans keeps the ask from Haiku and Sonnet prompts (the override ask judges those). A prompt
    that names a model above Sonnet goes to the model ask whatever else it says, unless `override` is its first word: that
    is the keyword form, which grants an override and no model (_grant_first_word)."""
    names = _names_models(text)
    if not names:
        return False
    if OVERRIDE_WORD.search(_outside_code(text)) is None:
        return True
    return bool(names & set(ABOVE_SONNET)) and PROMPT.match(text) is None


def _end_hold(session_id, path, family=None, why=""):
    """End the session's held model: delete its pass file when it holds `family` (any model when None, and a file that
    cannot be read). Returns ("opus-off", None) for an Opus hold, ("model-off", None, family) for another, else None when
    there was nothing to end or it holds another model. One `opus-off` line to guard.log."""
    hold = _read_hold(path)
    if hold is None or (isinstance(hold, dict) and family not in (None, hold["model"])):
        return None
    held = hold["model"] if isinstance(hold, dict) else family or "opus"
    try:
        os.remove(path)
    except FileNotFoundError:
        return None
    _log(session_id, "opus-off", ("%s: %s" % (held, why)) if why else held)
    return ("opus-off", None) if held == "opus" else ("model-off", None, held)


def _grant_end_word(session_id, prompt):
    """His end word as the whole prompt, after pasted blocks and reply quotes are cut: `no sonnet` or `sonnet off`. It ends
    the session's held model when it is that one (_end_hold). Never a model call. Returns what _end_hold returns, else None."""
    path = _path(session_id, "opus")
    said = END_WORD.fullmatch(_strip_quotes(_strip_blocks(prompt)).strip()) if path and isinstance(prompt, str) else None
    return _end_hold(session_id, path, (said.group(1) or said.group(2)).lower()) if said else None


def grant_model_ask(session_id, prompt, at, judge=None, transcript=None, source=None, scope_judge=None):
    """The owner's plain model ask (`use opus for the reviewers`, `opus builders 2h`, `run it on haiku`): the model he chose,
    held in the session's pass file, when a model says the prompt is his own present choice of one model (decision
    agent-model-cap, the owner's model name). `judge` is call_judge.model_ask unless a caller passes another: it returns the
    model family, False for a plain no, None for an error, a timeout or an odd answer. `scope_judge` is call_judge.opus_scope
    unless a caller passes another. Returns ("model" or "opus", until, role, end, model) for a hold written,
    ("opus-off" or "model-off", ...) when a judge no or an error ended a held model, else None.
    The words: a whole model word, outside pasted blocks, notices and reply quotes, from an owner prompt that passes the
    gates of _owner_ask and is no seed brief (_seed_turn, local or cloud), with no whole word `override` outside code spans.
    One prompt reaches one judge. The roles named and the length are _ask_scope's reading (MODEL_ROLES): a length he states
    is the hold's `until`; with none it ends at the next report, at his next typed prompt or after DEFAULT_ASK_LENGTH. A prompt whose every mention of
    the judged model is negated writes nothing, whatever the judge says (model_mentions); a question mark refuses nothing.
    A held model ends on a judge yes for another model (the file is replaced), a judge error (the file is deleted:
    his words could not be read, so no model he named earlier stays on), his end words (_grant_end_word), or a judge no
    when this turn negates the held model with no un-negated mention of it ("Do not use haiku": model_mentions; a later
    model word ends the earlier one). A judge no that negates another model, or names the held one un-negated, keeps it.
    A judge that answers a model the words do not name is an odd answer, so an error.
    A yes for Opus or Fable that names no role reads the owner's earlier typed prompts for the roles they name
    (_context_prompts, `scope_judge`), once, only when such a prompt exists: the every-role file goes down first and a valid
    answer narrows it, so a kill in the read (the prompt hook's timeout) leaves every role with no `opus-grant` line.
    Cost: for a prompt that names no model, nothing: the word test runs before any file read. For one that does, one tail
    read, one judge call (call_judge.model_ask, a Haiku call of at most OPUS_ASK_TIMEOUT s), one file write or delete, and
    that one scope call."""
    path = _path(session_id, "opus")
    if path is None or not isinstance(prompt, str):
        return None
    prompt = _typed(prompt)
    gated = _owner_ask(prompt, source, transcript, _model_wanted, strip_quotes=True)
    if gated is None:
        return None
    text, found, seed = gated
    if _seed_turn(found, prompt):
        return None  # a seed brief is the session that started this one speaking, never the owner's choice of a model
    try:
        if judge is None:
            from call_judge import model_ask
            judge = _logged(model_ask, session_id)
        family = judge(text)
    except Exception as exc:
        print("override: model ask clears the held model: %s" % " ".join(str(exc).split()), file=sys.stderr)
        family = None
    if family is not False and family not in _names_models(text):  # an error, an odd answer, or a model the words do not name
        if family is not None:  # a valid family the words do not name; an error or timeout (None) was recorded by the call
            from call_judge import note_odd_answer
            note_odd_answer("the answer names a model the owner's words do not")
        return _end_hold(session_id, path, why="the judge could not read the owner's words")
    if family is False or not model_mentions(text, family)[0]:
        hold = _read_hold(path)  # a no, or a yes the words negate, keeps the held model unless this turn negates it
        ends = isinstance(hold, dict) and hold["judged"] and _negates(text, hold["model"])
        return _end_hold(session_id, path, hold["model"], "the owner's turn negates it") if ends else None
    scope = _ask_scope(text)
    if scope is None or _names_two_models(text):
        return None
    length, roles = scope
    said = " ".join(text.split())
    end = None if _ask_lengths(text) else HOLD_END_REPORT  # a length he states is his; with none, the report or his next typed prompt ends it
    timing = getattr(family, "timing", "")  # the ask's durations, when the judge is call_judge.model_ask
    context = [] if roles or family not in ABOVE_SONNET else _context_prompts(found, prompt, seed)
    if context:
        # No scope means every role, so that file goes down first: the prompt hook's timeout can kill the process in the
        # scope read, and a kill must leave the every-role file. A valid answer then narrows it.
        _write_opus(session_id, path, at, length, None, said, family, end, log=False)
        if scope_judge is None:
            from call_judge import opus_scope
            scope_judge = _logged(opus_scope, session_id)
        try:
            roles = _scoped_roles(scope_judge, text, context)
        except BaseException:  # an interrupt or an exit during the read: log the every-role hold that stands
            _write_opus(session_id, path, at, length, None, said, family, end, timing=timing)
            raise
    return _write_opus(session_id, path, at, length, _file_role(roles), said, family, end, timing=timing)


# One prose line that is the whole keyword form (an override line inside a prose message counts):
# `override`, `override <n>[m|h]`, `override off`, or `override: <reason>`.
FENCED = re.compile(r"```.*?```|```.*|~~~.*?~~~|~~~.*", re.S)
INDENTED = re.compile(r"(?: {4}|\t)")  # markdown's code block: a line that starts with 4 spaces or a tab
KEYWORD_LINE = re.compile(r"override(?:\s*:\s*(\S.*)|\s+(off|\d+[mh]?)|\s+[A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)+(?:\s+\d+[mh]?)?)?", re.I)
NAMED_ASK = re.compile(r"\boverride\s+([A-Za-z0-9]+(?:-[A-Za-z0-9]+)+)(?![\w-])", re.I)  # the rule a plain ask names


def _keyword_line(prompt, pattern=KEYWORD_LINE):
    """The prompt text a prose line grants: the first whole line that is a keyword form (`pattern`: the override's, or the
    in service grant's SERVICE_LINE), after pasted or machine blocks, fenced blocks (backtick or tilde) and indented code
    lines are left out, as a string for the one grant path. None for no such line. A mention inside a sentence is no whole
    line, so it never grants."""
    if not isinstance(prompt, str):
        return None
    for line in FENCED.sub("\n", _strip_blocks(prompt, "\n")).splitlines():
        if not INDENTED.match(line) and pattern.fullmatch(line.strip()):
            return line.strip()
    return None


def grant(session_id, prompt, at, defer=True, transcript=None, source=None):
    """Write, replace or remove the session's override for one owner prompt. A keyword line inside a prose message
    counts (_keyword_line) when the first-word form of the prompt grants nothing, and only for an owner-typed prompt:
    the plain asks' gates (_owner_ask) refuse a notice, a fired task, an agent's `source`, and in a cloud session the
    seed brief, which its coordinator wrote. Only the line route reads the transcript."""
    typed = _typed(prompt)
    got = _grant_first_word(session_id, typed, at, defer, source, transcript)
    if got is None:
        got = _grant_end_word(session_id, typed)
        if got is not None:
            return got
        line = _keyword_line(typed)
        if line is not None and line != (typed.strip() if isinstance(typed, str) else None):
            try:
                gated = _owner_ask(typed, source, transcript, lambda text: True)
            except Exception as exc:  # a gate that cannot run grants nothing
                print("override: prose line grants nothing: %s" % " ".join(str(exc).split()), file=sys.stderr)
                return None
            if gated is not None:
                return _grant_first_word(session_id, line, at, False)
    return got


def _grant_first_word(session_id, prompt, at, defer=True, source=None, transcript=None):
    """Write, replace or remove the session's override for one owner prompt. A `source` outside FIRST_WORD_SOURCES (an agent's,
    a loop or schedule wakeup's, a poll event's, the SDK's) grants nothing: the words are not the owner's, and this route reads
    no other gate. Returns (kind, until) for a
    new override, ("off", None) when `override off` removed one, else None: the prompt is not a word. With `defer`, a
    first word `override` whose rest is no whole keyword form and holds a length returns None too, so the plain ask (grant_override_ask) judges it; grant_override_ask calls again
    with `defer` False for main's result."""
    said = PROMPT.match(prompt) if isinstance(prompt, str) else None
    path = _path(session_id)
    if not said or path is None or source not in FIRST_WORD_SOURCES or session_wrote(prompt, transcript):
        return None  # a check-in whose text starts with `override` is the session's own words (session_wrote)
    global _relaying
    if source == "system" and not _relaying:  # not known to be his typed words: the grant is marked, as a relay's is
        _relaying = True
        try:
            return _grant_first_word(session_id, prompt, at, defer, source, transcript)
        finally:
            _relaying = False
    reason = " ".join(said.group(1).split())  # one log line: newlines and tabs fold to spaces
    word = WORD.fullmatch(reason)
    if not word and WORD.fullmatch(reason.split(" ")[0]):
        return None  # a word after `off` or a length: ambiguous, grants nothing
    if not word and defer and ASK_LENGTH.search(reason):
        return None  # a plain ask with a length: grant_override_ask judges it
    form = None if word else _scoped_form(reason)
    if form:
        timed = form[1] is not None and form[3]
        # The timed hyphenated id takes a refusal of the rule in the log's tail, else an id on the rule list (owner, 10:31 CST
        # Dec 10 2026, "ah ok fix that then"); every other scoped form needs a refusal within ONCE_WINDOW.
        found = _recent_refusal(session_id, at, form[0], None if timed else ONCE_WINDOW)
        if not found and timed:
            found = _known_rule(form[0])
        if found:  # a rule this session was refused, or the list names: the grant is for that rule alone
            kind = "once" if form[1] is None else "timed"
            return _write_override(session_id, path, kind,
                                   at + ONCE_WINDOW if kind == "once" else _length_end(at, form[1], form[2]), found)
        if form[3]:
            return None  # a hyphenated id this session was not refused: grants nothing, and no plain ask judges it
    off, number, unit = word.groups() if word else (None, None, None)
    if off:
        try:
            os.remove(path)
        except FileNotFoundError:
            return None
        return "off", None
    if number is None:
        done = _write_once(session_id, path, at)
    else:
        done = _write_override(session_id, path, "timed", _length_end(at, number, unit))
    if reason and done[0] == "once":
        _log_reason(session_id, reason, at)
    return done


def _outside_code(text):
    """`text` with each backtick code span (a fenced block, an unclosed fence to the end, or an inline span) replaced by a
    space: a word inside one is quoted, never the owner's own."""
    return CODE_SPANS.sub(" ", text)


def _override_wanted(text):
    """True when the plain override ask may go to the judge on its words alone: the whole word `override` outside code
    spans with no NEGATIONS word or `off` within NEGATION_SPAN words of it, no `?`, and no whole model word above Sonnet (Opus
    or Fable: the model ask judges those, _model_wanted)."""
    clean = _outside_code(text)
    starts = {m.start() for m in OVERRIDE_WORD.finditer(clean)}
    if not starts or "?" in text or _names_models(text) & set(ABOVE_SONNET):
        return False
    words = list(ROLE_WORDS.finditer(clean))
    names = [m.group().lower() for m in words]
    return not any(_near_negation(names, at, OVERRIDE_NEGATIONS)
                   for at, match in enumerate(words) if match.start() in starts)


def _override_length(text):
    """(number, unit) of the one length in the plain override ask `text`, None for no length, False for words that are
    unclear (_ask_lengths). A bare number right after the prompt's own first word `override` is minutes: that word is
    read on `text` as typed, so a code span before it makes no first word. Code spans do not count."""
    first = PROMPT.match(text)
    rest = first.group(1) if first else ""
    bare = BARE_NUMBER.match(rest)
    lengths = _ask_lengths(_outside_code(text), (bare.group(1), "m") if bare and not ASK_LENGTH.match(rest) else None)
    return False if lengths is None else lengths[0] if lengths else None


def grant_override_ask(session_id, prompt, at, judge=None, transcript=None, source=None):
    """The owner's plain override ask (`yes override that`, `override that for 15 minutes please`): an override written
    when the model says the prompt is the owner's own present request to override a refusal (decision owner-override).
    `judge` is call_judge.override_ask unless a caller passes another. Returns (kind, until) for a new override, else
    None. A timed override for the one length in the words, else a one-act override with the ONCE_WINDOW. The module
    docstring holds the rules. Cost: one tail read and one judge call, only for a prompt that holds the whole word
    `override` outside code spans and passes _override_wanted and the gates (_owner_ask); the judge sees the stripped
    ask alone.
    A first word `override` is a keyword form grant() deferred. Every outcome but a judge yes for a timed override
    (a gate, unclear words, a judge no, an error or an odd answer) returns grant(defer=False): a reason form stays a
    one-act override with its reason logged, `override 15m please` stays nothing. A judge error never widens it."""
    path = _path(session_id)
    if path is None or not isinstance(prompt, str):
        return None
    prompt = _typed(prompt)
    first = PROMPT.match(prompt)
    keyword = first is not None
    form = _scoped_form(" ".join(first.group(1).split())) if first else None
    if form and form[3]:  # a hyphenated id grant() did not grant is no plain ask: no judge may widen it to a blanket grant
        return _grant_first_word(session_id, prompt, at, defer=False, source=source, transcript=transcript)

    def main():
        return _grant_first_word(session_id, prompt, at, defer=False, source=source, transcript=transcript) if keyword else None

    try:  # a gate that raises (a transcript read, an import) leaves main's result standing
        gated = _owner_ask(prompt, source, transcript, _override_wanted)
        length = _override_length(gated[0]) if gated else False
    except Exception as exc:
        print("override: plain ask grants nothing new: %s" % " ".join(str(exc).split()), file=sys.stderr)
        return main()
    if gated is None or length is False:
        return main()
    try:
        if judge is None:
            from call_judge import override_ask
            judge = _logged(override_ask, session_id)
        said_yes = judge(gated[0]) is True
    except Exception as exc:
        print("override: plain ask grants nothing new: %s" % " ".join(str(exc).split()), file=sys.stderr)
        said_yes = False
    if not said_yes or (length is None and keyword):
        return main()
    named = NAMED_ASK.search(_outside_code(gated[0]))
    rule = named and (_recent_refusal(session_id, at, named.group(1), None) or _known_rule(named.group(1)))
    if rule:  # the words name one rule, so the grant is for that rule alone and never a blanket one
        return _write_override(session_id, path, "once" if length is None else "timed",
                               at + ONCE_WINDOW if length is None else _length_end(at, *length), rule)
    if length is None:
        done = _write_once(session_id, path, at)
        _log_reason(session_id, " ".join(gated[0].split()), at)  # the keyword once logs its reason the same way
        return done
    return _write_override(session_id, path, "timed", _length_end(at, *length))


# ---------------------------------------------------------------- the relayed grant
#
# A relay (decision owner-override, ruling own-relayed-override-checked-quote, owner 21:35 CST Dec 16, 2026, and his 08:58 CST Dec 17
# pick "Whole-record quote") is a peer message that opens with a peer frame and holds one RELAY_LINE. Its words count only when
# they equal ONE WHOLE record the owner typed in the sender's chat, and a roadmap step carries them as a relayed yes (ruling
# own-relayed-yes-lasts-until-step-closes, owner 01:27 CST Dec 24, 2026): the yes counts while that step and its PR are open.
# Everything else fails closed: an unknown read, a cloud session that receives, two chat files for one id, a record the quote
# only cuts. There is no clock or age limit.
RELAY_NO_STEP, RELAY_CLOSED = "relay-no-step", "relay-closed"
RELAY_FIELD = "relayed_yes"  # the step's list of {"words", "by"}, written by triage (skill roadmap, "Lane and grants")
STEP_OPEN = ("open", "ready", "todo", "doing", "blocked")  # the step statuses a relayed yes counts under, any case
STEP_CLOSED = ("done", "dropped", "folded")  # the ones that end it; any other status is unknown and grants nothing
RELAY_REFUSED_KEY = "declined"  # a key file's text once a judge said no to its record; a step id is never this
RELAY_RULE = "owner-override"  # the rule column of the relay's guard.log lines
RELAY_UNREAD, RELAY_UNMATCHED, RELAY_SPENT = "relay-unread", "relay-unmatched", "relay-spent"
RELAY_SCHEDULED = "relay-scheduled"  # the prompt is text a session scheduled or the harness wrote (session_wrote)
RELAY_MISPLACED = "relay-misplaced"  # a Grant line that shares its line with other words
RELAY_SELF = "relay-self"  # the sender's chats hold the receiving session's own id: main allows no self-grant
RELAY_DECLINED = "relay-declined"  # the grants took the matched words and granted nothing (a judge no, an unreadable ask)
RELAY_SOURCE = OPUS_ASK_SOURCES[1]  # the `source` the matched words carry into the grant chain: "user", what the owner's own typed turn carries
RELAY_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}")  # a desktop session's or a chat's id as a file name: no separator, no dot
RELAY_KEY_FOLDER = ("state", "relay")  # one file per matched record: the step it is bound to, or RELAY_REFUSED_KEY
DESKTOP_PREFIX = "local_"  # a desktop session's id in a peer frame's `from`, ahead of its uuid


def _desktop_roots():
    """The folders that hold the desktop app's per-user data, per OS. The macOS one is `~/Library/Application Support`
    (measured). Windows reads APPDATA (unmeasured). Linux and CI have no such folder, so nothing resolves there and a relay
    grants nothing. The macOS root is tried on every OS, under HOME: where the folder is absent, it finds nothing."""
    roots = [os.path.join(os.path.expanduser("~"), "Library", "Application Support")]
    if os.environ.get("APPDATA"):
        roots.append(os.environ["APPDATA"])
    return roots


def desktop_record(local_id):
    """(record, None): the desktop app's own record of the session `local_id` (the uuid after `local_`), a dict, or (None, why) when
    unknown: an id that is no plain name, no record or more than one, an unreadable or odd record. Measured on macOS: the app keeps
    `<root>/Claude*/claude-code-sessions/<a>/<b>/local_<uuid>.json`."""
    if not isinstance(local_id, str) or not RELAY_ID.fullmatch(local_id):
        return None, "the sender's id is not a desktop session id"
    found = {os.path.realpath(hit) for root in _desktop_roots() for hit in glob.glob(
        os.path.join(glob.escape(root), "Claude*", "claude-code-sessions", "*", "*", "local_%s.json" % local_id))}
    if not found:
        return None, "the sender's desktop record is not found"
    if len(found) > 1:
        return None, "the sender has more than one desktop record"
    try:
        with open(found.pop(), encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None, "the sender's desktop record cannot be read"
    if not isinstance(data, dict):
        return None, "the sender's desktop record is not an object"
    return data, None


def desktop_chats(local_id):
    """(chat ids, None) of the desktop session `local_id` (desktop_record), current chat first and then its priorCliSessionIds (a
    compaction or resume starts a new chat file), or (None, why) when unknown. A record with no priorCliSessionIds key has no prior
    chats (the app writes the key only after a compaction or resume); a key of the wrong type is unknown."""
    data, why = desktop_record(local_id)
    if data is None:
        return None, why
    current, prior = data.get("cliSessionId"), data.get("priorCliSessionIds", [])
    if not isinstance(current, str):
        return None, "the sender's desktop record names no current chat"
    if not isinstance(prior, list) or not all(isinstance(one, str) for one in prior):
        return None, "the sender's desktop record lists its prior chats in a form that is not read"
    return [current] + [one for one in prior if one != current], None


def _chat_files(chat_id):
    """(every copy `<config dir>/projects/*/<chat_id>.jsonl`, None), or (None, why): an id that is no plain name (`../x` leaves
    the folder), or no copy. A session that changes its working folder leaves a copy of its chat in each folder; the id is a
    uuid, so every copy is the same chat."""
    if not isinstance(chat_id, str) or not RELAY_ID.fullmatch(chat_id):
        return None, "a chat id of the sender is not a plain name"
    hits = sorted(glob.glob(os.path.join(glob.escape(config_dir()), "projects", "*", chat_id + ".jsonl")))
    if not hits:
        return None, "a chat of the sender is not found"
    return hits, None


def transcript_for(chat_id):
    """The one chat file of `chat_id`, or None. The strict reader: a chat that is not found, or sits in more than one project
    folder, is UNKNOWN here, never the first hit. The relay reads every copy (_chat_files)."""
    hits = _chat_files(chat_id)[0]
    return hits[0] if hits and len(hits) == 1 else None


def _record_key(chat_id, rec):
    """The key of one owner record: its chat id and its own uuid, else a digest of the record's text."""
    ident = rec.get("uuid") if isinstance(rec.get("uuid"), str) else json.dumps(rec, sort_keys=True)
    return hashlib.sha256(("%s|%s" % (chat_id, ident)).encode("utf-8", "replace")).hexdigest()[:40]


def _whole_records(chat_id, wanted):
    """((key, text) of the records of chat `chat_id` whose whole text equals `wanted`, newest first, None), or (None, why) when
    the chat is UNKNOWN. The chat is every copy of its file; a record in several copies has one key (chat id and the record's
    own identity), so it is one record. A record counts only as _owner_text takes it (typed, no peer or system origin) and
    holds no pasted block, machine block or fenced code: the quote must be all of the record, whitespace folded, case kept.
    Each file is opened here first: _records_backward yields nothing for a file it cannot open, which would read as
    "no match"."""
    paths, why = _chat_files(chat_id)
    if paths is None:
        return None, why
    found, seen = [], set()
    for path in paths:
        try:
            with open(path, "rb"):
                pass
        except OSError:
            return None, "a chat of the sender cannot be opened"
        for rec in _records_backward(path, only=USER_LINE):
            text = _owner_text(rec, typed=True)
            if text is None or _strip_blocks(text) != text or FENCED.search(text):
                continue
            key = _record_key(chat_id, rec)
            if " ".join(text.split()) == wanted and key not in seen:
                seen.add(key)
                found.append((key, text))
    return found, None


def _relay_refused(session_id, decision, why):
    """One guard.log line for a relay that granted nothing, and one line to the session that receives."""
    _log(session_id, decision, why, RELAY_RULE)
    print("override: a relayed grant counts nothing (%s)." % why)
    return None


def _relay_pr_state(repo, number, folder=None):
    """'open', 'merged' or 'closed' for a step's PR: stall_watch.pr_state, the one `gh api` read of it. Raises when unknown."""
    import stall_watch  # lazy: only a relay that a step with a PR carries reads GitHub
    return stall_watch.pr_state(repo, number, folder)


def _relay_steps(cwd, wanted):
    """({slug: record} of the steps whose RELAY_FIELD holds `wanted` whole (whitespace folded, case kept), None), or
    (None, why) when the steps cannot be read. The steps are those of `cwd`'s repo at the local ref of origin's record
    branch, never fetched (ruled_store.step_records), so a step closed since the last fetch still reads open."""
    if not isinstance(cwd, str) or not cwd:
        return None, "the prompt names no folder to read the roadmap steps from"
    from guard_core import lint_dir  # lazy: only a matched relay needs the step reader
    lint = lint_dir()
    if lint not in sys.path:
        sys.path.insert(0, lint)
    import ruled_store
    records, state, bad = ruled_store.step_records(cwd)
    if state != "ok":
        return None, "the roadmap steps cannot be read (%s)" % state
    carry = {}
    for slug, step in records.items():
        entries = step.get(RELAY_FIELD)
        if isinstance(entries, list) and any(isinstance(entry, dict) and isinstance(entry.get("words"), str)
                                             and " ".join(entry["words"].split()) == wanted for entry in entries):
            carry[slug] = step
    if not carry and bad:
        return None, "a roadmap step file cannot be read"
    return carry, None


def _relay_step_live(step, cwd):
    """(None, "") while `step` and its PR are open, else (RELAY_CLOSED or RELAY_UNREAD, why). A step with no `pr` has no PR
    to end it. A PR is read from GitHub at each use: one `gh api` call."""
    status = step.get("status")
    if not isinstance(status, str):
        return RELAY_UNREAD, "the step names no status"
    if status.lower() in STEP_CLOSED:
        return RELAY_CLOSED, "the step that carries these words is %s" % status
    if status.lower() not in STEP_OPEN:
        return RELAY_UNREAD, "the step's status %s is not a known one" % status
    number = step.get("pr")
    if number in (None, ""):
        return None, ""
    try:
        state = _relay_pr_state(step.get("repo") or None, str(number).removeprefix("#"), cwd)
    except Exception as exc:
        return RELAY_UNREAD, "the step's PR cannot be read (%s)" % " ".join(str(exc).split())
    if state != "open":
        return RELAY_CLOSED, "the PR of the step that carries these words is %s" % state
    return None, ""


def _is_end_word(words):
    """True when `words`, the owner's whole record, is one plain line that ends a grant: `override off`, `no <model>` or
    `<model> off`. Any other form (two lines, a reply marker, a quote line) takes the step route, since `grant` can read a
    bare `override` line out of it and start one."""
    said = words.strip()
    return "\n" not in said and bool(END_WORD.fullmatch(said) or " ".join(said.lower().split()) == "override off")


def grant_relayed(session_id, prompt, at, judge=None, scope_judge=None, transcript=None, cwd=None):
    """A relayed override or held model (decision owner-override). The prompt opens with a peer frame and holds one RELAY_LINE
    (shared_names): `Grant: "<words>" (owner, <time>) covers <act>`, alone on its line. The act text and the time are never
    read. The sender is the frame's own `from="local_<uuid>"`, never text the relayer typed. A `from="uds:..."` frame (a
    socket peer, whose `from-session` is text the relayer chose) names no desktop record, so it is RELAY_UNREAD: no live
    desktop frame is measured to carry anything but `local_<uuid>`. The words count when they equal one whole record the
    owner typed in the sender's chat or one of its prior chats (desktop_chats, _chat_files, _whole_records), and a roadmap
    step of `cwd`'s repo carries them in RELAY_FIELD (_relay_steps) while that step and its PR are open (_relay_step_live).
    The first use binds the record to that step, so no other step revives it; while the step stays open the record counts
    any number of times. An end word (_is_end_word) skips the step and the key. Then they go to grant, grant_model_ask and grant_override_ask as the owner's typed turn (source RELAY_SOURCE), with the receiving session's own
    session id and no transcript: that is the whole route. No in service or brake line goes this way, and a refusal no
    override lifts stays: a relay writes only an override or a held model. Returns what the first of the three returns.
    Fails closed, each a guard.log line under RELAY_RULE and one line to the session that receives. RELAY_UNREAD: UNKNOWN (cloud session that receives,
    sender or chat not found, an unreadable copy of a chat, a step or PR that cannot be read, a key store that cannot be read
    or written, a grant whose write failed). RELAY_NO_STEP: no step carries the words. RELAY_CLOSED: the step or its PR is closed.
    RELAY_SELF: the sender's chats hold the receiving session's own id. RELAY_UNREAD's line says which cause, one reason each.
    RELAY_UNMATCHED: no whole record equals the quote, or the message holds two Grant lines. RELAY_SPENT: a judge said no to every matching record.
    RELAY_SCHEDULED: session_wrote reads the whole relayed prompt against the receiving session's `transcript` and each chat of the
    sender, so a prompt a session scheduled (CronCreate, ScheduleWakeup) or the harness wrote grants nothing, whatever it
    quotes. RELAY_MISPLACED: a Grant line that shares its line. RELAY_DECLINED: the grants granted nothing. The binding is
    written before the grant, as a file in state/relay/; a judge no or a judge error marks it refused, so the same record
    cannot be asked again; a new binding is removed when the grant itself raised (a read or write failed). Every chat of the
    sender must read: one unknown chat is RELAY_UNREAD. No clock. Cost: no read for a prompt with no peer frame; for a matched
    record, the two git starts of the step read and one `gh api` call for each step tried that has a PR."""
    if relay_line_re is None or not PEER_FRAME_TAGS or _path(session_id) is None or not isinstance(prompt, str):
        return None
    text = _typed(prompt).lstrip()
    transcript_mod = _transcript_module()
    if not transcript_mod.opens_with_frame({"message": {"content": prompt}}, PEER_FRAME_TAGS):
        return None
    pattern = relay_line_re()
    lines = [hit for hit in (pattern.fullmatch(line.strip()) for line in text.splitlines()) if hit]
    if not lines:
        if any(pattern.search(line) for line in text.splitlines()):
            return _relay_refused(session_id, RELAY_MISPLACED, "the Grant line shares its line with other words")
        return None  # a peer message with no quote
    if len(lines) > 1:
        return _relay_refused(session_id, RELAY_UNMATCHED, "the message holds more than one Grant line")
    if FIRED_TASK.search(prompt):  # a fired scheduled task's block holds text the harness wrote, as _owner_ask reads it
        return _relay_refused(session_id, RELAY_SCHEDULED, "the prompt holds a fired scheduled task's block")
    if os.environ.get(LANE_ENV) or _cloud():
        return _relay_refused(session_id, RELAY_UNREAD, "a cloud session cannot read the sender's chat")
    start = text.find("<cross-session-message")  # the frame opens_with_frame found, past any app block ahead of it
    sender = transcript_mod.CROSS_SESSION_FROM.match(text, start) if start >= 0 else None
    local = sender.group(1) if sender else ""
    chats, why = (desktop_chats(local[len(DESKTOP_PREFIX):]) if local.startswith(DESKTOP_PREFIX)
                  else (None, "the frame's sender is not a desktop session"))
    if chats is None:
        return _relay_refused(session_id, RELAY_UNREAD, why)
    if session_id in chats:
        return _relay_refused(session_id, RELAY_SELF, "the sender is this session: a session grants itself nothing")
    wanted = " ".join(lines[0].group("words").split())
    chat_reads = [(chat_id,) + _whole_records(chat_id, wanted) for chat_id in chats]
    for _, records, why in chat_reads:
        if records is None:
            return _relay_refused(session_id, RELAY_UNREAD, why)
    chat_records = [(chat_id, records) for chat_id, records, _ in chat_reads]
    if any(session_wrote(prompt, path) for path in [transcript] + [path for chat_id in chats for path in _chat_files(chat_id)[0] or ()]):
        return _relay_refused(session_id, RELAY_SCHEDULED, "the prompt is text a session scheduled or the harness wrote")
    matched = [(key, words) for chat_id, records in chat_records for key, words in records]
    if not matched:
        return _relay_refused(session_id, RELAY_UNMATCHED, "no whole record the owner typed equals the quote")
    if _is_end_word(matched[0][1]):  # ending a grant is no yes: it needs no step, and may be relayed again
        try:
            return grant(session_id, matched[0][1], at, transcript=None, source=RELAY_SOURCE)  # never a judge, which could grant
        except Exception as exc:
            return _relay_refused(session_id, RELAY_UNREAD, "the grant could not end (%s)" % " ".join(str(exc).split()))
    steps, why = _relay_steps(cwd, wanted)
    if steps is None:
        return _relay_refused(session_id, RELAY_UNREAD, why)
    if not steps:
        return _relay_refused(session_id, RELAY_NO_STEP, "no roadmap step carries these words as a relayed yes")
    folder = os.path.join(config_dir(), *RELAY_KEY_FOLDER)
    refusal = (RELAY_SPENT, "a judge said no to that record of the owner already")
    live = {}
    for key, words in matched:
        keyfile = os.path.join(folder, key + ".key")
        try:
            with open(keyfile, encoding="utf-8") as handle:
                bound = handle.read()
        except FileNotFoundError:
            bound = None
        except (OSError, ValueError):
            return _relay_refused(session_id, RELAY_UNREAD, "the relay key store cannot be read")
        if bound in ("", RELAY_REFUSED_KEY):  # an empty file is a use written before steps bound a record
            continue
        if bound is not None and bound not in steps:
            refusal = (RELAY_NO_STEP, "the step this record is bound to no longer carries these words")
            continue
        chosen = None
        for slug in [bound] if bound is not None else sorted(steps):
            if slug not in live:
                live[slug] = _relay_step_live(steps[slug], cwd)
            if live[slug][0] is None:
                chosen = slug
                break
            refusal = live[slug]
        if chosen is None:
            continue
        if bound is None:
            try:
                os.makedirs(folder, exist_ok=True)
                with open(keyfile, "x", encoding="utf-8") as handle:
                    handle.write(chosen)
            except OSError:  # a racing relay of the same record wrote it first, or the store cannot be written
                return _relay_refused(session_id, RELAY_UNREAD, "the relay key store cannot be written")
        try:
            result = _relay_chain(session_id, words, at, judge, scope_judge)
        except Exception as exc:  # a read or write of the grant failed: nothing was granted, so a new binding is undone
            if bound is None:
                try:
                    os.remove(keyfile)
                except OSError:
                    pass
            return _relay_refused(session_id, RELAY_UNREAD, "the grant could not run (%s)" % " ".join(str(exc).split()))
        if result is None and bound is not None:  # it granted before: a later judge no or error keeps the binding
            return _relay_refused(session_id, RELAY_DECLINED, "the owner's words, quoted whole, granted nothing")
        if result is None:  # a judge no or error that ended no hold: the record is never asked again
            try:
                _write_text(keyfile, RELAY_REFUSED_KEY)
            except OSError:
                return _relay_refused(session_id, RELAY_UNREAD, "the relay key store cannot be written")
            return _relay_refused(session_id, RELAY_DECLINED, "the owner's words, quoted whole, granted nothing")
        return result
    return _relay_refused(session_id, *refusal)


def _write_text(path, text):
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def _cloud():
    from shared_names import is_cloud  # lazy: the one home of the cloud check
    return is_cloud()


def _relay_chain(session_id, words, at, judge, scope_judge):
    """The matched words through the three grants, in local_time.grant_override's order, as the owner's typed turn. An
    exception goes to the caller, which removes a new binding."""
    global _relaying
    _relaying = True
    try:
        return (grant(session_id, words, at, transcript=None, source=RELAY_SOURCE)
                or grant_model_ask(session_id, words, at, judge=judge, transcript=None, source=RELAY_SOURCE, scope_judge=scope_judge)
                or grant_override_ask(session_id, words, at, transcript=None, source=RELAY_SOURCE))
    finally:
        _relaying = False


def _service_folder():
    return os.path.join(config_dir(), "state", "override", SERVICE_FOLDER)


def _service_path(name):
    """The in service file of `name` (lower case), or None when `name` cannot be a file name under service/."""
    if not isinstance(name, str) or not SERVICE_NAME.fullmatch(name):
        return None
    return os.path.join(_service_folder(), name.lower() + ".json")


def _wired_scripts():
    """The script names settings.json wires as hooks, from the settings.json beside hooks/ (the config folder's copy may be
    absent or another's). None when it cannot be read."""
    try:
        with open(os.path.join(os.path.dirname(HOOKS_DIR), "settings.json"), encoding="utf-8") as handle:
            events = json.load(handle)["hooks"]
        commands = [hook["command"] for rows in events.values() for row in rows for hook in row["hooks"]]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    return {name.lower() for command in commands for name in re.findall(r"/(?:hooks|lint)/([\w.-]+\.py)", command)}


def _rule_list():
    """The rule ids the guards emit (rule_audit.emitted_rule_ids, the one list), else None when it cannot be read."""
    try:
        return list(_lint_module("rule_audit").emitted_rule_ids())
    except Exception:
        return None


def _known_rule(word):
    """`word` as the rule list spells it when the list names it (any case), else None: not listed, or the list is unreadable."""
    return next((rule for rule in _rule_list() or () if rule.lower() == word.lower()), None)


def _service_refusal(name):
    """Why an in service grant of `name` grants nothing, else None. A rule id must be one the guards emit
    (rule_audit.emitted_rule_ids, the one list); a hook name must be a script settings.json wires and that calls
    set_override_context, the mark of a hook that refuses through refuse(): a hook that blocks any other way has no lift
    point, so a grant would do nothing."""
    low = name.lower()
    if low in SERVICE_NEVER:
        return "it never goes in service"
    if low.endswith(".py"):
        if low not in (_wired_scripts() or ()):
            return "settings.json wires no hook of that name"
        try:
            with open(os.path.join(HOOKS_DIR, low), encoding="utf-8") as handle:
                lifts = "set_override_context(" in handle.read()
        except OSError:
            lifts = False
        return None if lifts else "that hook blocks without refuse(), so no grant reaches it yet"
    rules = _rule_list()
    if rules is None:
        return "the guards' rule ids could not be read"
    return None if low in {rule.lower() for rule in rules} else "no guard emits that rule id"


def grant_service(session_id, prompt, at, transcript=None, source=None):
    """The owner's in service words (decision in-service): `in service <name>` (every session), `in service here <name>`
    (this session and its agents), `in service off <name>` or `in service off` (end one grant or all). Only an owner-typed
    prompt grants, as the whole prompt or a whole line of a prose prompt (_keyword_line): the gates are the plain asks'
    (_owner_ask), on every route. The words never start with `override`, so no override form reads them. Returns
    ("service", None, name, here) for a grant, ("service-off", None, name or None, count) for an end,
    ("service-refused", None, name, why) for a name no grant may take (nothing is written), else None: not these words.
    Cost: a prompt with no whole line `in service ...` reads nothing. A rule id costs one parse of the guard files."""
    if not isinstance(prompt, str):
        return None
    typed = _typed(prompt)
    try:
        gated = _owner_ask(typed, source, transcript, lambda text: _keyword_line(text, SERVICE_LINE) is not None)
    except Exception as exc:  # a gate that cannot run grants nothing
        print("override: in service grants nothing: %s" % " ".join(str(exc).split()), file=sys.stderr)
        return None
    if gated is None:
        return None
    mode, name = SERVICE_LINE.fullmatch(_keyword_line(gated[0], SERVICE_LINE)).groups()
    mode = (mode or "").lower()
    if mode == "off":
        try:
            paths = [_service_path(name)] if name else [os.path.join(_service_folder(), f)
                                                        for f in os.listdir(_service_folder()) if f.endswith(".json")]
        except OSError:
            paths = []  # no folder: nothing is in service
        ended = 0
        for path in paths:
            try:
                os.remove(path)
                ended += 1
            except (OSError, TypeError):  # TypeError: a name that cannot be a file name has no file
                pass
        return "service-off", None, name, ended
    if not name or (mode == "here" and not (isinstance(session_id, str) and SESSION_ID.fullmatch(session_id))):
        return None  # `in service here` with no name, or no session to bind it to
    why = _service_refusal(name)
    if why:
        return "service-refused", None, name, why
    _write_override(session_id if mode == "here" else None, _service_path(name), SERVICE_KIND, None, name.lower())
    return "service", None, name, mode == "here"


def brake_mode_path():
    """The brake mode file (decision machine-load-brake, the modes): <config dir>/state/brake-mode.json. The one home of the path:
    grant_mode writes it and guard_load_brake.brake_mode reads it."""
    return os.path.join(config_dir(), "state", "brake-mode.json")


def grant_mode(session_id, prompt, at, transcript=None, source=None):
    """The owner's brake mode words (decision machine-load-brake, the modes): `brake light`, `brake turbo 8h`, `brake turbo 30m`,
    `brake normal`. Only an owner-typed prompt writes, as the whole prompt or a whole line of a prose prompt (_keyword_line),
    through the gates of grant_service (_owner_ask), and a local or cloud seed brief writes nothing either (_seed_turn). An
    agent's, a notice's, a system's, a loop's, a schedule's, a poll's and the SDK's words write nothing: the `source` gate is
    OPUS_ASK_SOURCES. The file is {"mode", "until": an ISO time or null, "id": the session, "at"}; `brake normal` removes it. No
    timer: the brake compares `until` when it reads the file. Returns ("brake", until, mode) for a mode, ("brake-off", None,
    "normal") for `brake normal`, else None: not these words. Cost: a prompt with no whole line `brake ...` reads nothing."""
    if not isinstance(prompt, str):
        return None
    typed = _typed(prompt)
    try:
        gated = _owner_ask(typed, source, transcript, lambda text: _keyword_line(text, BRAKE_LINE) is not None)
        if gated is None or _seed_turn(gated[1], typed):
            return None
    except Exception as exc:  # a gate that cannot run writes nothing
        print("override: brake mode writes nothing: %s" % " ".join(str(exc).split()), file=sys.stderr)
        return None
    mode, number, unit = BRAKE_LINE.fullmatch(_keyword_line(gated[0], BRAKE_LINE)).groups()
    mode = mode.lower()
    path = brake_mode_path()
    if mode == "normal":
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
        return "brake-off", None, "normal"
    until = _length_end(at, number, unit) if number else None
    _write(path, {"mode": mode, "until": until.astimezone(timezone.utc).isoformat() if until else None,
                  "id": session_id if isinstance(session_id, str) else None, "at": at.astimezone(timezone.utc).isoformat()})
    return "brake", until, mode


def _sweep_claims(folder):
    """Delete claim markers older than CLAIM_KEEP. A newer one may still stop a racer that read its
    override before the override was spent."""
    import time
    try:
        names = os.listdir(folder)
    except OSError:
        return
    for name in names:
        if name.endswith(".claim"):
            marker = os.path.join(folder, name)
            try:
                if time.time() - os.path.getmtime(marker) > CLAIM_KEEP:
                    os.remove(marker)
            except OSError:
                pass


def _claim(path, raw):
    """True for the one call that creates this override's claim marker, else False. The marker holds the pid of the process that
    made it (_spent_by_parent reads it); a marker an older grant left empty still claims."""
    marker = "%s.%s.claim" % (path, hashlib.sha256(raw).hexdigest()[:32])
    try:
        fd = os.open(marker, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except OSError:
        return False  # another call claimed it first, or the marker cannot be made: no override
    try:
        os.write(fd, str(os.getpid()).encode("ascii"))
    except OSError:
        pass  # the claim stands with no pid: the spender's own children lift nothing
    finally:
        os.close(fd)
    _claimed_here.add(marker)
    return True


def _spent_by_parent(path, raw, parent):
    """True when this override's claim marker names the pid `parent`: the process that spent the grant is this call's parent."""
    marker = "%s.%s.claim" % (path, hashlib.sha256(raw).hexdigest()[:32])
    try:
        with open(marker, encoding="ascii") as handle:
            return handle.read().strip() == str(parent)
    except (OSError, ValueError):
        return False


def _claimed_by_this_call(path, raw):
    """True when this process created the claim marker of this override, so a repeat refusal of the granted rule in the
    same call is lifted by the grant that the first one spent."""
    return "%s.%s.claim" % (path, hashlib.sha256(raw).hexdigest()[:32]) in _claimed_here


def give_back():
    """Free each one-act claim this process made, for an act that did not happen after all: the grant lifts the next
    refusal of its rule until it ends."""
    while _claimed_here:
        try:
            os.remove(_claimed_here.pop())
        except OSError:
            pass  # the claim stands: the grant stays spent


def _log_reason(session_id, reason, at):
    """Write the owner's reason as one guard.log line through the guard's own locked writer. A lone
    surrogate cannot be encoded, so it becomes `?` before the write rather than losing the line."""
    _log(session_id, "override-reason", reason[:LOG_REASON_MAX].encode("utf-8", "replace").decode("utf-8"),
         "owner-override")


def _log(session_id, decision, detail, rule=OPUS_RULE):
    import guard_core  # lazy: only a grant that logs needs it
    guard_core.set_log_session(session_id)
    guard_core.record("UserPromptSubmit", decision, rule, detail)


def _parse_when(text):
    """An ISO-8601 time (a trailing Z is UTC, a time with no offset is read as UTC) as an aware datetime, else None."""
    if not isinstance(text, str):
        return None
    try:
        when = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return when if when.tzinfo is not None else when.replace(tzinfo=timezone.utc)


def _lower_roles(role):
    """The file's `role` (None, one role, a list) with each role lower case, the form a spawn's role is compared in."""
    return [r.lower() for r in role] if isinstance(role, list) else role.lower() if isinstance(role, str) else None


def _read_hold(path):
    """The session's pass file at `path` as a dict {model, until, role, end, at, said, judged}, None when it is absent,
    OPUS_UNREAD when it cannot be read or has the wrong shape. `model` is the family it holds, Opus when the file has none
    (an old keyword grant wrote none); `judged` is true only when the file names its model, as a judged plain ask writes it.
    `role` is None, one role or a list, lower case; the roles of an Opus file must be OPUS_ROLES or Explore, those of
    another model's file any names (MODEL_ROLES: Explore too). `end` is None or HOLD_END_REPORT; `at` is None when the file has
    none or none that reads."""
    try:
        with open(path, "rb") as handle:
            data = json.loads(handle.read().decode("utf-8"))
        until, role = datetime.fromisoformat(data["until"]), data["role"]
        model = data.get("model", "opus")
        roles = role if isinstance(role, list) else [role]  # null, one role, or a list of roles
        if (data["kind"] != "opus" or until.tzinfo is None or (isinstance(role, list) and not role)
                or (model != "opus" and model not in MODEL_FAMILIES) or data.get("end") not in (None, HOLD_END_REPORT)
                or any(r is not None and (not isinstance(r, str) or (model == "opus" and opus_role(r) != r and r.lower() != "explore"))
                       for r in roles)):
            return OPUS_UNREAD
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return OPUS_UNREAD
    said = data.get("said")
    return {"model": model, "until": until, "role": _lower_roles(role), "end": data.get("end"),
            "at": _parse_when(data.get("at")), "said": said if isinstance(said, str) else "",
            "judged": "model" in data}


REPORT_BLOCK = re.compile(r"^\s*>", re.M)  # a report is a block of `>` lines, so a reply with none is no report
ASSISTANT_LINE = re.compile(rb'"type":\s*"assistant"')  # the transcript lines that can hold a reply, found before any parse
INTERRUPT_NOTE = "[Request interrupted by user"  # the harness's own record after an Esc, with or without " for tool use]": no prompt of his
USER_LINE = re.compile(rb'"type":\s*"(?:user|attachment)"')  # the transcript lines that can hold an owner prompt (one typed while the session runs is a queued_command attachment), found before any parse


def _assistant_text(rec):
    """The text blocks of an assistant record joined by newlines, else ""."""
    message = rec.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, list):
        return "\n".join(b["text"] for b in content if isinstance(b, dict) and isinstance(b.get("text"), str))
    return content if isinstance(content, str) else ""


def _report_shape_ok():
    """lint/report_guard.py report_shape_ok, the one test of a report's shape. Imported on demand: only a hold that ends at
    the report, with a reply after it that holds a block of `>` lines, needs it."""
    return _lint_module("report_guard").report_shape_ok


def _report_since(at, transcript, records=None, report_ok=None):
    """True when an assistant reply stamped after `at` is a report (`report_ok`, report_guard.report_shape_ok by default). The
    reads go backward from the end of the transcript at path `transcript` (_records_backward), or through the parsed
    `records` the caller already holds, and stop at the first record stamped at or before `at`, so the cost is the
    replies since the hold. An agent's own record (isSidechain) is no report of the session. A transcript that cannot be
    read finds no report: the hold stays until `until`. A shape test that cannot load or run counts the reply as a report,
    so the hold ends."""
    for rec in reversed(records) if records is not None else _records_backward(transcript, ASSISTANT_LINE):
        if not isinstance(rec, dict):
            continue
        sent = _parse_when(rec.get("timestamp"))
        if sent is not None and sent <= at:
            return False
        if rec.get("type") != "assistant" or rec.get("isSidechain"):
            continue
        text = _assistant_text(rec)
        if not REPORT_BLOCK.search(text):
            continue
        try:
            report_ok = report_ok or _report_shape_ok()
            if report_ok(text):
                return True
        except Exception:
            return True  # an unreadable shape test ends the hold: with no hold the guard refuses, the stricter side
    return False


def _typed_prompt_since(hold, transcript=None, records=None):
    """True when the owner typed a prompt after the one that named `hold`: the end of a hold with no length of its own
    (a flow's end: decision owner-override, section The held model). The reads go backward from the end of the transcript at path
    `transcript` (_records_backward), or through the parsed `records`, over the owner's typed turns only (_owner_text): a
    task-notification, a side-session or CI event, a peer message, an interrupt note (INTERRUPT_NOTE: an Esc mid-flow) and an
    agent's own record (isSidechain) are not his words.
    The naming prompt is the latest typed turn whose words are the hold's `said`, else the latest one stamped at or before the
    hold's `at`, else the first one stamped after it (its record may be written after the hook's `at`). A hold with an empty
    `said` (a file the judge wrote with no words) has no words to match, so only the stamps name the prompt. It never ends its
    own hold. A transcript that cannot be read finds no prompt: the hold stays until `until`. Cost, on demand: one backward
    read, which stops at the naming prompt or at a second typed turn."""
    said, at, typed = hold["said"], hold["at"], 0
    for rec in reversed(records) if records is not None else _records_backward(transcript, USER_LINE):
        if not isinstance(rec, dict) or rec.get("isSidechain"):
            continue
        text = _owner_text(rec)
        if text is None or text.lstrip().startswith(INTERRUPT_NOTE):
            continue
        sent = _parse_when(rec.get("timestamp"))
        if said and " ".join(_strip_quotes(_strip_blocks(text)).split()) == said:
            return typed > 0
        if sent is not None and sent <= at:
            return typed > 0
        typed += 1
        if typed > 1 and not said:
            return True  # a second typed turn after `at`: the first is the naming one
    return typed > 1


def _turn_negates_hold(hold, transcript=None, records=None):
    """True when `hold` is a judged hold and the owner's latest typed turn (the transcript at path `transcript`, or the
    parsed `records`) negates its model with no un-negated mention of it (_negates): "Do not use haiku" after a held haiku,
    or "don't use opus for the audit" after a held Opus; "don't use haiku, use opus" keeps a held Opus. A later model word
    ends the earlier one, and the prompt hook ends the hold on a judge no or an error (grant_model_ask); this read ends it
    for a call that comes before the hook has deleted the file, or when the hook did not run. A model-less file (a keyword
    grant left on disk) ends only on `opus off` and its own length. Cost, on demand: one backward read to the owner's last
    turn."""
    if not hold["judged"]:
        return False
    if records is not None:
        text = next((t for t in (_owner_text(rec) for rec in reversed(records)) if t is not None), None)
    else:
        text = latest_owner_text(transcript)
    return _negates(text, hold["model"])


def _hold_live(hold, at, transcript=None, records=None, report_ok=None):
    """True when the held model `hold` (_read_hold) is live at `at`: the one liveness test model_override and _take_opus share, so
    the guard's reads and the turn-end model line cannot disagree. Live means `at` is before its `until` (a backstop: it may
    end a hold sooner, never later than the flow), a hold with `end` "report" has no report after it (_report_since) and no
    typed prompt after the one that named it (_typed_prompt_since), and the owner's latest typed turn does not negate its model
    (_turn_negates_hold). A file with no `at` cannot tell, so only `until` ends it. Reads the transcript at path `transcript`
    or the parsed `records`. Writes nothing."""
    if at >= hold["until"]:
        return False
    if hold["end"] == HOLD_END_REPORT and hold["at"] is not None and (
            _report_since(hold["at"], transcript, records, report_ok) or _typed_prompt_since(hold, transcript, records)):
        return False
    return not _turn_negates_hold(hold, transcript, records)


def model_override(session_id, transcript=None, records=None, report_ok=None, at=None):
    """The session's live model hold as a dict (_read_hold), else None: the one reader the guard and the turn-end model line
    share, so the two cannot disagree. Live is _hold_live at `at` (now by default). Cost, on demand: one open of the pass
    file; for a hold that ends at the report, the replies and the typed prompts since it; for a judged hold of a model other
    than Opus, one read of the owner's last turn. It writes nothing."""
    path = _path(session_id, "opus")
    hold = _read_hold(path) if path else None
    if not isinstance(hold, dict) or not _hold_live(hold, now() if at is None else at, transcript, records, report_ok):
        return None
    return hold


def _take_opus(session_id, spawn_role, at, transcript=None, model=None):
    """OPUS_LIFTED when the session's pass file covers a spawn of spawn_role on `model` now, OPUS_UNREAD when the file
    exists but cannot be read, else None. A held model lifts only a spawn on that model (`model` None is an Opus spawn,
    the Opus ceiling's own call): a held sonnet lifts no Opus ceiling, a model-less file (Opus) lifts no Fable
    spawn, and a held Fable lifts a Fable spawn only. The hold must be live (_hold_live) for the transcript at path `transcript`."""
    path = _path(session_id, "opus")
    if path is None:
        return None
    hold = _read_hold(path)
    if not isinstance(hold, dict):
        return hold
    role = hold["role"]
    if isinstance(role, list) and str(spawn_role).lower() in role:
        role = str(spawn_role).lower()  # a list that names the spawn's role covers it as that one role
    if role is not None and role != str(spawn_role).lower():
        return None
    if hold["model"] != ("opus" if model is None else _family(model)):
        return None
    return OPUS_LIFTED if _hold_live(hold, at, transcript) else None


def session_id_in(env):
    """The session record id (session_<x>) that the mapping `env` names as cse_<x>, or None when it is unset or of another shape.
    A separate function from `remote_session_id`, which the check fuzz calls with a hook input as its one argument."""
    remote = env.get(LANE_ENV) or ""
    rest = remote[len(LANE_ENV_PREFIX):] if remote.startswith(LANE_ENV_PREFIX) else ""
    return LANE_PREFIX + rest if rest else None


def remote_session_id():
    """The session record id (session_<x>) the env names as cse_<x>, or None when the env is unset or of another shape."""
    return session_id_in(os.environ)


def _lane_id(session_id):
    """The lane's id as a step's `lane` field names it, or None. A set env value of another shape is no id."""
    if os.environ.get(LANE_ENV):
        lane = remote_session_id()
    else:
        lane = session_id
    if not isinstance(lane, str) or not SESSION_ID.fullmatch(lane) or lane[0] == ".":
        return None
    return lane


def _grant_role(grant):
    """The role a well-formed grant covers: None for every role, else one role from OPUS_ROLES. Raises
    ValueError for a grant of the wrong shape or an unknown role."""
    if (not isinstance(grant, dict) or "role" not in grant or grant.get("by") != "triage"
            or not isinstance(grant.get("words"), str) or not grant["words"].strip()):
        raise ValueError("grant shape")
    if datetime.fromisoformat(grant["at"]).tzinfo is None:
        raise ValueError("grant time has no offset")
    role = grant["role"]
    if role is not None and (not isinstance(role, str) or opus_role(role) != role):
        raise ValueError("unknown role")
    return role


def _grant_family(grant):
    """The model a well-formed grant lifts: the one model its `words` name, Opus when they name none (a grant written
    before the owner's words named a model), else None for words that name two or more, which lift nothing."""
    named = _names_models(grant["words"])
    return "opus" if not named else next(iter(named)) if len(named) == 1 else None


def _take_step(session_id, spawn_role, cwd, family="opus"):
    """STEP_LIFTED when the one step bound to this lane grants a spawn of spawn_role on the model `family`, STEP_UNREAD
    when a record that names the lane has the wrong shape, or a step file is no JSON object and no record lifts, else
    None. A grant lifts the model its words name (_grant_family), Opus or Fable alike. Sets _step_read to the step
    (or the unreadable file) the decision names."""
    global _step_read
    _step_read = None
    lane = _lane_id(session_id)
    if lane is None or not isinstance(cwd, str) or not cwd:
        return None
    from guard_core import lint_dir  # lazy: only a spawn refusal that no held model lifted needs the step reader
    lint = lint_dir()
    if lint not in sys.path:
        sys.path.insert(0, lint)
    import ruled_store  # lint/ruled_store.py, the one reader of the step folder
    records, state, bad = ruled_store.step_records(cwd)
    if state != "ok":
        return None  # no ref, no repository, no steps folder or a git error: no lift
    bound = []
    for slug in sorted(records):
        step = records[slug]
        if step.get("lane") != lane:
            continue  # the id appears in another field or as part of a longer id
        _step_read = slug + ".json"
        try:
            grants = step.get("grants", [])
            if not isinstance(grants, list) or not isinstance(step.get("status"), str):
                raise ValueError("record shape")
            roles = [(_grant_role(grant), _grant_family(grant)) for grant in grants]
        except (ValueError, KeyError, TypeError, AttributeError):
            return STEP_UNREAD
        bound.append((str(step.get("id") or slug), step["status"], roles))
    _step_read = None
    if len(bound) == 1:
        step_id, status, roles = bound[0]
        role = str(spawn_role).lower()
        if status != "done" and any((r is None or r == role) and held == family for r, held in roles):
            _step_read = step_id
            return STEP_LIFTED
    if bad:
        _step_read = sorted(bad)[0]
        return STEP_UNREAD  # a step file that is no JSON object may name the lane: refused, and logged as unread
    return None  # no step or two steps bind the lane, or the grant lifts nothing here


def step_read():
    """The step the last take() named for a step decision, or None."""
    return _step_read


def _read_service(path):
    """The in service file at `path` as {name, session} (session None: every session), None when it is absent, SERVICE_UNREAD
    when it cannot be read: not JSON, not an object, a kind that is not SERVICE_KIND, a name that is not the file's own, or a
    session that is no id."""
    unread = SERVICE_UNREAD
    try:
        with open(path, "rb") as handle:
            data = json.loads(handle.read().decode("utf-8"))
        name, session = data["name"], data.get("session")
        if (data["kind"] != SERVICE_KIND or not isinstance(name, str)
                or name.lower() + ".json" != os.path.basename(path)
                or (session is not None and not (isinstance(session, str) and SESSION_ID.fullmatch(session)))):
            return unread
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return unread
    return {"name": name.lower(), "session": session}


_service_read = None  # the name of the grant the last in_service call lifted by, for the lift notice


def in_service(session_id, rule, hook):
    """(SERVICE, name) when an in service grant covers a refusal of `rule` that the hook script `hook` makes: a grant named
    for the rule, or for the hook, that is every session's or this session's (`here`). (SERVICE_UNREAD, name) when a file
    that could cover it cannot be read, else None. A rule in SERVICE_NEVER is covered by no grant. It only reads, so nothing
    is spent and a lift stands until the owner ends it. Sets the name for service_read."""
    global _service_read
    _service_read = None
    if isinstance(rule, str) and rule.lower() in SERVICE_NEVER:
        return None
    unread = None
    for name in (rule, hook):
        path = _service_path(name)
        grant = _read_service(path) if path else None
        if grant == SERVICE_UNREAD:
            unread = unread or (SERVICE_UNREAD, name.lower())
        elif grant and grant["session"] in (None, session_id):
            _service_read = grant["name"]
            return (SERVICE, grant["name"])
    return unread


def service_read():
    """The name of the in service grant the last take() lifted by, or None."""
    return _service_read


def take(session_id, agent_id, at, rule=None, spawn_role=None, cwd=None, transcript=None, model=None, lifted=(), hook=None,
         typed_only=False, blanket_only=False):
    """LIFTED when the override lifts this refusal (a one-act override is spent), UNREAD when its file
    exists but cannot be read, else None. Of calls racing for one one-act override, only the one that
    creates its claim marker wins. For the Opus ceiling refusal (rule OPUS_RULE with a spawn_role: a spawn on Opus or
    on Fable) the pass file is read first, on the spawn's own model (_take_opus), then the step grant (STEP_LIFTED or
    STEP_UNREAD) on the spawn's own model (_take_step), so a lift either one covers spends no one-act override. `cwd` is the call's directory, where the step grant is read.
    For the model floor and the role row (HOLD_ONLY_RULES) it reads the pass file for a spawn on `model`, but those
    refusals pass no spawn model, so the file never matches and a held model lifts neither (the floor reads the owner's
    word, `owner_names_model`; the row reads the hold, `role_hold_verdict`, both in the guard). `transcript` is the
    session's, where a hold that ends at the report is read. `lifted` holds the rules an override lifted earlier in this
    call: a scoped one-act grant that this call spent lifts a repeat of its rule, and no other rule. A scoped grant
    lifts only a refusal of its own rule (`rule`). `hook` is the file name of the hook that refuses (guard_core's
    set_override_context): with it, an in service grant (in_service) for the rule or the hook lifts first, so the lift
    spends no one-act override. A caller that passes none (rm_prompt_answer.py) is covered by no grant. With `typed_only`,
    only an override the owner typed lifts: no relayed or `system` grant and no in service grant. With `blanket_only`, a
    grant scoped to a rule lifts nothing."""
    opus = _take_opus(session_id, spawn_role, at, transcript, model) if rule == OPUS_RULE and spawn_role is not None else None
    if rule in HOLD_ONLY_RULES:
        opus = _take_opus(session_id, spawn_role, at, transcript, model or "")
    if opus == OPUS_LIFTED:
        return opus
    step = None
    family = _family(model or "opus")
    if rule == OPUS_RULE and spawn_role is not None and family in ABOVE_SONNET:  # a step grant lifts the model its words name
        try:  # an error in the step read is no lift, and it never stops the override read below
            step = _take_step(session_id, spawn_role, cwd, family)
        except Exception:
            step = None
        if step == STEP_LIFTED:
            return step
    if typed_only:  # no in service grant covers it
        return _take_override(session_id, agent_id, at, rule, lifted, typed_only=True, blanket_only=blanket_only) or opus or step
    covered = in_service(session_id, rule, hook) if hook else None
    if covered and covered[0] == SERVICE:
        return SERVICE
    return _take_override(session_id, agent_id, at, rule, lifted) or opus or step or (covered and SERVICE_UNREAD)


def _read_override(path):
    """(kind, until, raw, rule) of a once, timed or scoped override file (rule is None for a blanket one), None when it is
    absent, UNREAD when it cannot be read."""
    rule = None
    try:
        with open(path, "rb") as handle:
            raw = handle.read()
        data = json.loads(raw.decode("utf-8"))
        kind = data["kind"]
        until = datetime.fromisoformat(data["until"])
        if kind in (ONCE_RULE, TIMED_RULE):
            rule = data["rule"]
            if not isinstance(rule, str) or not rule:
                return UNREAD
        elif kind not in ("once", "timed"):
            return UNREAD
        if until.tzinfo is None:
            return UNREAD
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return UNREAD
    return kind, until, raw, rule


def timed_live(session_id, at, rule=None):
    """True when the session holds a timed override that is live at `at`. With `rule`, a timed grant scoped to that rule
    counts too: the owner's grant of it. It only reads: a one-act override is never spent, and an unreadable file is no
    grant."""
    path = _path(session_id)
    read = _read_override(path) if path else None
    if not isinstance(read, tuple) or at >= read[1]:
        return False
    if read[0] == "timed":
        return True
    return read[0] == TIMED_RULE and rule is not None and read[3].lower() == rule.lower()


def _take_override(session_id, agent_id, at, rule=None, lifted=(), scoped_only=False, parent=None, typed_only=False,
                   blanket_only=False):
    """LIFTED when the session's override lifts a refusal of `rule` (a one-act override is spent), UNREAD when its file cannot
    be read, else None. With `scoped_only` a blanket override lifts nothing and is left unspent: the CPU wait's lift
    (guard_load_brake._owner_lift) takes only a grant the owner scoped to the rule. With `parent`, a scoped one-act grant
    that the process with that pid spent lifts too (_spent_by_parent): the spender's own child waits under the same grant.
    A frozen path (FROZEN_RULE) is lifted only by a scoped grant that the owner typed in this session (`untyped` marks any other).
    `typed_only` and `blanket_only` are take()'s."""
    path = _path(session_id)
    if path is None:
        return None
    read = _read_override(path)
    if not isinstance(read, tuple):
        return read
    kind, until, raw, scope = read
    if at >= until:
        return None
    if scope is not None and (rule is None or rule.lower() != scope.lower()):
        return None  # a scoped grant lifts its own rule only, and a refusal of another rule leaves it unspent
    if (scoped_only or rule == FROZEN_RULE) and scope is None:
        return None
    if blanket_only and scope is not None:
        return None
    if (typed_only or rule == FROZEN_RULE) and json.loads(raw.decode("utf-8")).get("untyped"):
        return None
    if kind in ("timed", TIMED_RULE):
        return LIFTED
    if kind == "once" and agent_id:
        return None  # the blanket one-act override never reaches an agent's call
    if (scope is not None or typed_only) and rule in lifted and _claimed_by_this_call(path, raw):
        return LIFTED
    if not _claim(path, raw):
        return LIFTED if parent is not None and _spent_by_parent(path, raw, parent) else None
    return LIFTED
