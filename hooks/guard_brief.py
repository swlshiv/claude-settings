"""The guard's brief family: what a brief to an agent may claim, run and repeat.

guard.py is the only entry point, and it calls these checks in its fixed order. The family holds the brief-claim probe
scan (rule brief-claim-has-probe), the prior-work search check on a spawn (rule spawn-searches-existing-builds), the
destructive-git scan of a brief (rule brief-destructive-git), the dead-name check on a start (rule brief-dead-name), and the reader the brief printer shares
(spawn_brief_hits). `hit` refuses the dead-name rule.
Other files reach these names through `guard`. This module's own `Rule index:` section lists each rule added
here; guard.py's header lists the earlier ones.

Rule index:
  brief-dead-name  deny. An Agent, Task or create_session brief with a whole `Step:` or `Ruling:` line of prose that
                   names a step with no file on the record branch, or a ruling that neither the record branch nor main
                   holds and that is no decision or rule name, after a fetch. A decision, rule or ruling of the
                   pointer checkout or the guard's own folder passes, and so does a step on the shared home's record
                   branch. So does any step or ruling name when the shared record cannot be read, and any ruling name
                   when no shared home is found. A name in a fence, an indented block or an HTML comment is not judged.
                   A failed read or fetch passes, and so do a repo with no record branch here, `Step: none`, a plan
                   label, a bare name that ends in a period, a `Lane brief:` slug, a brief that may name another repo
                   (a repo, checkout or worktree line, a path, a URL or an `owner/name` word), a cloud start on another
                   repo and a blind, refuter or audit brief. An override lifts it. (decision lane-brief-from-step)
"""
# INSTALL_ID = "uninstalled"

import difflib
import glob
import os
import re
import sys

from git_reads import checkout_repo, fetch_remote, silence_window
from guard_agent_spawn import WORKFLOW_TOOL, role_key, spawn_inputs
from guard_core import (
    PRIOR_WORK_EXEMPT_ROLES, REFUTER_ROLE, _segment_cd_target, _segment_git_c_target, lint_dir, refuse,
    segment_tokens, shell_abs, split_segments,
)
from guard_merge import prior_work_agent_hit, prior_work_lane_hit, settings_roots, spawn_role_of
from guard_pointer import pointer_checkout
from guard_rule9 import SPAWN_TOOLS, script_agent_calls
from guard_shared_tree import in_any_session_scratchpad, shared_tree_match
from shared_names import CREATE_SESSION_TOOL, opens_fence


# BRIEF CLAIMS NEED A PROBE (rule brief-claim-has-probe, decision brief-claim-has-probe). A brief to a builder or a
# test-author that says what main, origin/main or "today" passes, allows, accepts, refuses, rejects or blocks for an
# input must carry the probe that showed it: a command line that holds the input, and a result line under it. The scan
# reads the brief in one pass, line by line, and masks each line's quoted spans once (_claim_mask). An input is a
# backtick span, a double-quoted string (backticks inside it too, so a quoted case text is one data span, not a claim)
# or a single-quoted one that opens after a non-word character; an apostrophe or a lone quote opens nothing, and a lone
# backtick reads to the line's end. A claim is a clause in the active form (a subject, then the verb) or the passive
# form (`X` is refused on main), and the clause ends at ", so", ", and" or ", then". The subject is `main` or
# `origin/main` with the verb next to it (so "the main session" is no subject), or today with it, they, guard, hook,
# rule or check. A backticked `main` is still the word. The verb may be negated (doesn't refuse, never refuses) or be
# "lets ... through". The verb may be a base or -ing form before "on main" or "today" ("`a` and `b` pass on main",
# "listed `X` as passing on main"). A leading "On main," or "Today" before the inputs and the verb is a claim too, and
# so is a subject with "today" later ("The guard refuses `x` today"). With no input after the verb, the clause takes
# every input of its own only when nothing but today, now or punctuation follows the verb. A claim clause with no
# input of its own that says it or them, or says both, all, each or these at its end, before "of them", "of these"
# or "of those", or before a count word (all three, both cases, each one, both today), takes the inputs of its own
# sentence if it has any, else those of the sentence, or the run of list lines, right before it; one that ends with ":"
# takes the list lines after it, up to a "Controls ...:" heading. Fenced text is read too. A NUL in a brief is a space. A path after in, at, from, under, inside, within or via is a locator, not an input.
# Cost: pure text work inside the one guard call. No process, no file.
BRIEF_CLAIM_ROLES = ("builder", "test-author")
_CLAIM_VERB = r"(?:passes|passed|allows|allowed|accepts|accepted|refuses|refused|rejects|rejected|blocks|blocked)"
_CLAIM_BASE = r"(?:pass|allow|accept|refuse|reject|block)"
_CLAIM_THROUGH = r"\b(?=[^.!?;]*\bthrough\b)"   # lets counts as a verb only with through after it
_CLAIM_NOT = r"(?:(?:does|did|do)\s+not|(?:does|did|do)n['\u2019]t)\s+"
_CLAIM_ADVERB = r"(?:(?:still|also|now|today|currently|already|even|always|never)\s+)?"
_CLAIM_MAIN = r"(?<![\w/.-])(?:origin/main|main)(?![\w/-])(?!\.\w)"
_CLAIM_ING = r"(?:passing|allowing|accepting|refusing|rejecting|blocking)"
_CLAIM_ANY = r"(?:" + _CLAIM_VERB + r"|" + _CLAIM_BASE + r"|" + _CLAIM_ING + r")"
_CLAIM_SUBJECT = r"(?:it|they|guard|hook|rule|check)"
_CLAIM_ACTS = (_CLAIM_ADVERB + r"(?:" + _CLAIM_VERB + r"\b|lets" + _CLAIM_THROUGH
               + r"|" + _CLAIM_NOT + _CLAIM_ADVERB + r"(?:" + _CLAIM_BASE + r"\b|let" + _CLAIM_THROUGH + r"))")
_CLAIM_ACTIVE_LEAD = (r"(?:" + _CLAIM_MAIN + r"|(?<![\w/.-])today,?\s+(?:(?:the|this)\s+)?" + _CLAIM_SUBJECT + r")\s+"
                      + _CLAIM_ACTS)
BRIEF_CLAIM_ACTIVE_LEAD = re.compile(_CLAIM_ACTIVE_LEAD, re.IGNORECASE)
BRIEF_CLAIM_ACTIVE = re.compile(
    _CLAIM_ACTIVE_LEAD
    # A subject first and "today" later in the sentence: "The guard refuses `x` today."
    + r"|(?<![\w/.-])(?:(?:the|this)\s+)?" + _CLAIM_SUBJECT + r"\s+" + _CLAIM_ACTS + r"(?=[^.!?;]*\btoday\b)",
    re.IGNORECASE)
BRIEF_CLAIM_TODAY = re.compile(r"\btoday\b", re.IGNORECASE)
BRIEF_CLAIM_PASSIVE = re.compile(
    r"(?:\b(?:is|are|was|were|gets|get)\s+)?\b" + _CLAIM_ANY + r"\b\s+"
    r"(?:(?:on|by)\s+(?:origin/main|main)(?![\w/-])|today\b)", re.IGNORECASE)
# A leading "On main," or "Today" then the inputs, then the verb: "On main, `a` passes." The inputs are the masked
# spans between the frame and the verb.
BRIEF_CLAIM_FRAMED = re.compile(
    r"(?<![\w/.-])(?:on\s+(?:origin/main|main)(?![\w/-])|today\b),?\s+"
    r"(?:\x00\d+\x00(?:\s*,\s*(?:and\s+)?|\s+and\s+|\s+)?)+" + _CLAIM_ADVERB + r"(?:" + _CLAIM_NOT + r")?"
    + _CLAIM_ADVERB + _CLAIM_ANY + r"\b", re.IGNORECASE)
BRIEF_CLAIM_SPAN = re.compile(
    r"(`+)(.+?)\1(?!`)|`+(.*)$|\"([^\"\n]+)\"|(?<!\w)'([^'`\n]+)'(?!\w)")
BRIEF_CLAIM_MASK = re.compile(r"\x00(\d+)\x00")
BRIEF_CLAIM_LOCATOR = re.compile(r"\b(?:in|at|from|under|inside|within|via)\s+$", re.IGNORECASE)
BRIEF_CLAIM_BREAK = re.compile(r",\s+(?:so|and|then)\b", re.IGNORECASE)
# it and them are referents anywhere in the clause. both, all, each and these only at the clause end, or before
# "of them", "of these" or "of those": "main passes all tests" has no referent, "main passes all of them" has one.
BRIEF_CLAIM_REFERENT = re.compile(
    r"\b(?:it|them)\b|\b(?:both|all|each|these)\b(?=[\s.!?:;,)]*$|\s+of\s+(?:them|these|those)\b)", re.IGNORECASE)
# A count word that names the inputs before it: "all three", "both cases", "these two", "each one", "both today".
_CLAIM_COUNT_WORD = r"(?:one|ones|two|three|four|five|six|seven|eight|nine|ten|\d+|cases?|inputs?)"
BRIEF_CLAIM_COUNT = re.compile(
    r"\b(?:both|all|each|these)\s+(?:" + _CLAIM_COUNT_WORD + r"\b(?:\s+(?:today|now)\b)?|(?:today|now)\b)[\s.!?:;,)]*$",
    re.IGNORECASE)
# What may follow a verb for the active form to take every input of its clause: today, now and punctuation only.
BRIEF_CLAIM_BARE = re.compile(r"(?:\s|[.,:;!?)\"']|\b(?:today|now)\b)*", re.IGNORECASE)
# A heading that closes a claimed list: "Controls that must still pass:", bare, bulleted or numbered.
BRIEF_CLAIM_HEADING = re.compile(r"(?:(?:[-*+]|\d+[.)])\s+)?controls?\b[^:]*:\s*$", re.IGNORECASE)
BRIEF_CLAIM_LIST = re.compile(r"(?:[-*+]|\d+[.)])\s")
BRIEF_CLAIM_COMMAND = re.compile(
    r"(?:(?:cd\s[^&|;\n]*&&|echo\s[^|\n]*\||[A-Za-z_]\w*=\S*|time)\s+)*"
    r"(?:\S*/)?(?:python3?|git|verdict|bash|sh|node|npm|npx|pytest|gh|grep|rg|jq)(?=\s|$)")
BRIEF_CLAIM_INLINE = re.compile(r"`([^`]+)`(.*)$")
BRIEF_CLAIM_REASON = (
    "The brief says what main, origin/main or today does with an input, and carries no probe for it. Add the probe, "
    "or drop the claim. The probe is the command you ran, on a line of its own, that holds the input in quotes (in a "
    "fence, in backticks, or after `$ `): for example `python3 ...`, `git show origin/main:<path>` piped into it, or "
    "`verdict ...`; and its result line right under it. Each input with no probe: %s. "
    "(decision brief-claim-has-probe, a brief's claim about main carries the probe that showed it)"
)


def _claim_mask(text: str):
    """The line with each input masked as \\x00n\\x00, and the inputs in the order met. A backticked main stays the
    word, so it can be a subject."""
    spans = []
    text = text.replace("\x00", " ")   # a NUL in a brief would read as a marker of its own

    def mask(hit):
        body = next((g for g in hit.groups()[1:] if g is not None), "").strip()
        if hit.group(1) and body.lower() in ("main", "origin/main"):
            return body
        spans.append(body)
        return "\x00%d\x00" % (len(spans) - 1)

    return BRIEF_CLAIM_SPAN.sub(mask, text), spans


def _claim_refers(text: str) -> bool:
    """True when the clause text says it, them, or a count of inputs (both, all three, each one, these two today)."""
    return bool(BRIEF_CLAIM_REFERENT.search(text) or BRIEF_CLAIM_COUNT.search(text))


def _claim_active(sentence: str):
    """The leftmost active-form match in one masked sentence, or None. The subject-first form needs "today" later in
    its sentence, so it is searched only up to the last "today": its lookahead then ends there and the scan stays
    linear in the sentence."""
    clause = BRIEF_CLAIM_ACTIVE_LEAD.search(sentence)
    late = None
    for late in BRIEF_CLAIM_TODAY.finditer(sentence):
        pass
    if late is not None:
        subject = BRIEF_CLAIM_ACTIVE.search(sentence, 0, late.end())
        if subject is not None and (clause is None or subject.start() < clause.start()):
            return subject
    return clause


def _claim_clause(sentence: str, marks: list):
    """The claim in one masked sentence, or None. A claim is (claimed, refer): the inputs its clause names, and, when
    it names none, "after" for a clause that ends with ":", "before" for one that says both, all, them, it, each or
    these, else None. The active form names the inputs after its verb, the passive form those before it; either falls
    back to every input in its clause. marks are the sentence's (offset, input) pairs."""
    clause = _claim_active(sentence)
    passive = clause is None
    framed = False
    if passive:
        clause = BRIEF_CLAIM_PASSIVE.search(sentence)
        if clause is None:
            clause = BRIEF_CLAIM_FRAMED.search(sentence)
            framed = True
            if clause is None:
                return None
    lo = max((b.end() for b in BRIEF_CLAIM_BREAK.finditer(sentence, 0, clause.start())), default=0)
    stop = BRIEF_CLAIM_BREAK.search(sentence, clause.end())
    hi = stop.start() if stop else len(sentence)
    first, last = (clause.start(), clause.end()) if framed else (lo, clause.start()) if passive else (clause.end(), hi)
    claimed = [item for at, item in marks if first <= at < last]
    if not claimed and (passive or BRIEF_CLAIM_BARE.fullmatch(sentence, clause.end(), hi)):
        claimed = [item for at, item in marks if lo <= at < hi]
    refers = _claim_refers(sentence[first:last])
    if not claimed and not passive and refers:   # "Edit `x`, because main refuses it."
        claimed = [item for at, item in marks if lo <= at < hi]
    if claimed:
        return claimed, None
    if sentence[lo:hi].rstrip().endswith(":"):
        return [], "after"
    return [], "before" if refers else None


def _claim_line(text: str) -> list:
    """One line's sentences, in order, each as (inputs, claim): the sentence's inputs with locators left out, and its
    claim from _claim_clause, or None."""
    plain, spans = _claim_mask(text)
    sentences = []
    for sentence in re.split(r"(?<=[.!?;])\s+", plain):
        marks = []
        for m in BRIEF_CLAIM_MASK.finditer(sentence):
            item = spans[int(m.group(1))]
            locator = (bool(BRIEF_CLAIM_LOCATOR.search(sentence[:m.start()])) and len(item.split()) == 1
                       and ("/" in item or "." in item))
            if item and not locator:
                marks.append((m.start(), item))
        sentences.append(([item for _, item in marks], _claim_clause(sentence, marks)))
    return sentences


def _claim_rows(brief: str) -> list:
    """The rows of a brief, in line order, for brief_claim_gaps: ("claim", [inputs]), ("cmd", text, result or None),
    ("out", text) and ("fence", None). A result is only the row right after its command, so a fence marker or a claim
    ends it. A fence marker with no partner is a plain line. A line that holds a claim is a claim row first, so it is
    never its own probe. A claim that refers back takes the inputs of the sentence before it, or of the whole run of
    list lines before it; a claim that ends with ":" takes the inputs of the list lines after it."""
    lines = brief.split("\n")
    marks = [i for i, line in enumerate(lines) if line.strip().startswith("```")]
    if len(marks) % 2:
        marks.pop()
    marks = set(marks)
    rows, fenced = [], False
    before, block, waiting = [], [], None   # the inputs a referent takes; the list run; the claim that takes a list
    for i, line in enumerate(lines):
        if i in marks:
            fenced = not fenced
            rows.append(("fence", None))
            continue
        text = line.strip()
        if not text:
            continue
        command = text if fenced else text[2:] if text[:2] in ("$ ", "> ") else None
        if command is not None and BRIEF_CLAIM_COMMAND.match(command.lstrip("$> ")):
            rows.append(("cmd", command, None))
            before, block, waiting = [], [], None
            continue
        listed = bool(BRIEF_CLAIM_LIST.match(text))
        sentences = _claim_line(text)
        own = [item for inputs, _ in sentences for item in inputs]
        if waiting is not None and not own and BRIEF_CLAIM_HEADING.match(text):
            waiting = None
        elif listed and waiting is not None:
            waiting.extend(own)
        else:
            waiting = None
        claimed, takes_list = [], False
        for inputs, claim in sentences:
            if claim:
                items, refer = claim
                claimed.extend(before if refer == "before" else items)
                takes_list = takes_list or refer == "after"
            before = inputs
        block = (block + own) if listed else []
        if listed:
            before = block
        if claimed or takes_list:
            rows.append(("claim", claimed))
            if takes_list:
                waiting = claimed
            continue
        inline = BRIEF_CLAIM_INLINE.match(text) if text.startswith("`") and not fenced else None
        if inline and BRIEF_CLAIM_COMMAND.match(inline.group(1).lstrip("$> ")):
            rows.append(("cmd", inline.group(1), inline.group(2).strip(" -:=>–—→") or None))
        else:
            rows.append(("out", text))
    return rows


def _claim_probed(key: str, texts: list) -> bool:
    """True when a probe line holds the input as a whole argument: the same text between quotes, or the whole line.
    A longer input that merely contains it, such as `git push --force` for `git push`, is another input."""
    shown = re.compile(r"(?:^|['\"`])" + re.escape(key) + r"(?:$|['\"`])")
    return any(shown.search(text) for text in texts)


def brief_claim_gaps(brief) -> list:
    """The inputs a brief claims something about for main or today, with no probe, in the order claimed. An input has a
    probe when a command line holds it, or the result line right under that command does, and that result line is
    there (_claim_probed). A brief that is not text claims nothing. Pure."""
    if not isinstance(brief, str):
        return []
    rows = _claim_rows(brief)
    probes = []
    for i, row in enumerate(rows):
        if row[0] != "cmd":
            continue
        result = row[2]
        if result is None and i + 1 < len(rows) and rows[i + 1][0] == "out":
            result = rows[i + 1][1]
        if result is not None:
            probes.append([" ".join(row[1].split()), " ".join(result.split())])
    gaps = []
    for row in rows:
        for item in row[1] if row[0] == "claim" else ():
            key = " ".join(item.split())
            if item not in gaps and not any(_claim_probed(key, texts) for texts in probes):
                gaps.append(item)
    return gaps


def brief_claim_hit(tool: str, tool_input) -> list:
    """Every input an Agent or Task brief to a builder or a test-author claims about main with no probe, or []."""
    if tool not in SPAWN_TOOLS or role_key(tool_input.get("subagent_type")) not in BRIEF_CLAIM_ROLES:
        return []
    return brief_claim_gaps(tool_input.get("prompt"))


# A BRIEF MUST NOT ORDER A DISCARD (rule brief-destructive-git, rule shared-trees-no-destructive-git). A brief that tells a
# builder to run a command the shell guard refuses starts a lane that hits the refusal, or one that works around it. The
# scan reads only the command-shaped parts of a brief: a backtick span, a line inside a fence, and a line led by `$ `.
# Each part is cut by the shell guard's own `split_segments` and judged by its own `shared_tree_match`, so this rule holds
# no git verb list. A brief has no tree, so no subject is read and the match alone decides. Only a working-tree discard counts:
# the branch and worktree deletes `shared_tree_match` also returns stay with the shell guard. Only a writing role is
# judged: READ_ONLY in hooks/agent_brief.py is the one home of the read-only roles, and a plugin prefix
# (my-plugin:reviewer) is dropped as the SubagentStart hook drops it. Passes: a segment whose own `git -C` target, else
# the `cd` before it, is under ANY session's scratchpad (parent ruling 11:42 CST; the shell guard passes only the calling
# session's own); a line with `Must deny:` or `Add a case:` before the part (case data for a test-author); a part with a
# negator in its own clause, within 4 words before it, where "avoid" and "without" count only as the word directly
# before it (a prohibition); and a part under a negating heading. A negating heading is a line that ends with ":" once
# `*`, `_` and a leading bullet are stripped, and holds a negator with a run verb within 2 words after it ("Never run:",
# "Do not run any of these:"). Its cover holds across blank lines, over a fence opened under it, and over bullets nested
# under it; it ends at the next prose line that is no bullet, or at a bullet no deeper than a bullet heading. A Workflow
# script is read through `_brief_spawns`, which counts each agent() call whatever its model. Cost: pure text work inside
# the one guard call. No process, no file.
try:
    from agent_brief import READ_ONLY  # noqa: E402  the one home of the read-only roles, shared with the SubagentStart hook
except Exception:  # fail closed (decision guard-hooks-fail-closed): with no read-only list, every role is judged
    READ_ONLY = frozenset()
BRIEF_DESTRUCTIVE_SPAN = re.compile(r"(`+)(.+?)\1(?!`)")
BRIEF_DESTRUCTIVE_CASE_DATA = re.compile(r"must deny:|add a case:", re.IGNORECASE)  # glossary-ok: the marker text briefs carry
BRIEF_DESTRUCTIVE_NEGATORS = ("never", "no", "don't", "do-not", "shouldn't", "mustn't", "can't", "cannot")
BRIEF_DESTRUCTIVE_NEXT_TO = ("avoid", "without")   # a negator only as the word directly before the part
BRIEF_DESTRUCTIVE_RUN_VERBS = ("run", "use", "call", "execute", "type")
BRIEF_DESTRUCTIVE_NOT = re.compile(r"\b(?:do|must|should|can)\s+not\b", re.IGNORECASE)
BRIEF_DESTRUCTIVE_LIST_COMMA = re.compile(r"\x00\s*,\s*(?:(?:and|or|nor)\s+)*(?=\x00|$)", re.IGNORECASE)
BRIEF_DESTRUCTIVE_BULLET = re.compile(r"\s*(?:[-*+]|\d+[.)])\s")
BRIEF_DESTRUCTIVE_SKIP = ("branch-delete", "worktree-remove", "worktree-prune")
BRIEF_DESTRUCTIVE_REASON = (
    "The brief orders a command that throws away work in a checkout other sessions share, and no step puts it back. "
    "Drop the order from the brief, or move that work to a scratch repo under the session's scratchpad. "
    "(rule shared-trees-no-destructive-git; decision guard-guards-mistakes-only, a guard stops Claude's mistakes)"
)


def _brief_words(text: str) -> list:
    """The lower-case words of `text`, with emphasis marks gone and each two-word "do not" form read as one word."""
    text = BRIEF_DESTRUCTIVE_NOT.sub("do-not", re.sub(r"[*_]", "", text.replace("’", "'")))
    return [w.strip("\"'()[]:").lower() for w in text.split()]


def _brief_heading(line: str) -> bool:
    """True for a line that heads a prohibited list: it ends with ":" and a negator has a run verb within 2 words."""
    bullet = BRIEF_DESTRUCTIVE_BULLET.match(line)
    text = re.sub(r"[*_]", "", line[bullet.end():] if bullet else line).strip()
    if not text.endswith(":"):
        return False
    words = _brief_words(text)
    return any(word in BRIEF_DESTRUCTIVE_NEGATORS + BRIEF_DESTRUCTIVE_NEXT_TO
               and any(verb in BRIEF_DESTRUCTIVE_RUN_VERBS for verb in words[at + 1:at + 3])
               for at, word in enumerate(words))


def _brief_commands(prompt: str):
    """Yield (command text, line text before it, covered) for each command-shaped part of a brief: a backtick span, a
    line in a fence, and a line led by `$ `. `covered` is true for a part under a negating heading's cover.
    A lone backtick opens nothing, and a line led by a triple-backtick span closed on itself is no fence."""
    fenced, covered, cover_indent = False, False, -1
    for line in prompt.replace("\x00", " ").splitlines():
        stripped = line.strip()
        if opens_fence(stripped):
            fenced = not fenced
            continue
        if fenced:
            yield stripped, "", covered   # a fence keeps the cover it opened under
            continue
        if not stripped:
            continue                      # a blank line keeps the cover
        bullet = bool(BRIEF_DESTRUCTIVE_BULLET.match(line))
        indent = len(line) - len(line.lstrip())
        heading = _brief_heading(line)
        if heading:
            covered, cover_indent = True, (indent if bullet else -1)
        elif not bullet or indent <= cover_indent:
            covered = False
        if stripped.startswith("$ "):
            yield stripped[2:], "", False
        for span in BRIEF_DESTRUCTIVE_SPAN.finditer(line):
            yield span.group(2).strip(), line[:span.start()], covered and not heading


def _brief_prohibits(before: str) -> bool:
    """True when a negator sits in the same clause as the command, within 4 words before it; "avoid" and "without"
    count only as the word directly before it."""
    # an earlier span reads as one word, so "Never run `a` or `b`" keeps its negation for `b`
    # a comma after a span, with only "or"/"and" before the next span, continues the list and drops the earlier spans
    # from the negator's window; a comma before plain words ends the clause
    # a span becomes a NUL, which no prose word holds, so "fix, `git reset`" is no list; a NUL already in the brief
    # reads as a space first, so it cannot pose as a span
    spans = BRIEF_DESTRUCTIVE_SPAN.sub("\x00", before.replace("\x00", " "))
    listed = BRIEF_DESTRUCTIVE_LIST_COMMA.sub("", spans)
    words = _brief_words(re.split(r"[;.,]", listed)[-1])
    return any(word in BRIEF_DESTRUCTIVE_NEGATORS for word in words[-4:]) \
        or bool(words) and words[-1] in BRIEF_DESTRUCTIVE_NEXT_TO


def _brief_target(segment: str, moved):
    """(this segment's own target, the `cd` target in force after it): its `git -C` path, else the `cd` before it."""
    words = segment_tokens(segment) if segment.strip() else None
    if not words:
        return moved, moved
    own = _segment_git_c_target(words)
    moved = _segment_cd_target(words) or moved
    return (moved if own is None else own), moved


def _brief_spawns(tool: str, tool_input):
    """Yield each spawn whose brief this rule reads, as (`subagent_type`, `prompt`). Unlike spawn_inputs, a Workflow
    agent() call counts whatever its model (none, or held in a variable). An agentType the scan cannot read is the
    default role, which writes, so its brief is judged. A prompt the scan cannot read yields nothing."""
    if tool == WORKFLOW_TOOL and isinstance(tool_input.get("script"), str):
        for prompt, bodies in script_agent_calls(tool_input["script"]):
            keys, unseen = {}, set()
            for k, u, _ in bodies:
                keys.update(k)
                unseen |= u
            if prompt is not None:
                yield {"subagent_type": None if "agentType" in unseen else keys.get("agentType"), "prompt": prompt}
    else:
        yield from spawn_inputs(tool, tool_input)


def brief_destructive_hit(tool: str, tool_input) -> str:
    """The first command an Agent, Task or Workflow brief orders that discards a working tree, or ""."""
    read_only = {role.lower() for role in READ_ONLY}
    for spawn in _brief_spawns(tool, tool_input):
        prompt = spawn.get("prompt")
        role = role_key(spawn.get("subagent_type")).rsplit(":", 1)[-1]   # plugin prefix: my-plugin:reviewer
        if not isinstance(prompt, str) or role in read_only:
            continue
        for command, before, covered in _brief_commands(prompt):
            if covered or BRIEF_DESTRUCTIVE_CASE_DATA.search(before) or _brief_prohibits(before):
                continue
            moved = None
            for segment in split_segments(command):
                target, moved = _brief_target(segment, moved)
                match = shared_tree_match(segment) if segment.strip() else None
                if match and match[1] not in BRIEF_DESTRUCTIVE_SKIP \
                        and not (target is not None and in_any_session_scratchpad(shell_abs(target, None) or target)):
                    return command
    return ""


def brief_claim_check(tool: str, tool_input):
    """(reason, matched) when a builder's or test-author's brief claims what main or today does with an input and shows
    no probe (rule brief-claim-has-probe), else None."""
    claimed = brief_claim_hit(tool, tool_input)
    if not claimed:
        return None
    named = ", ".join("`" + item[:120].replace("`", "'") + "`" for item in claimed)
    return BRIEF_CLAIM_REASON % named, named


def spawn_search_check(tool: str, tool_input, transcript, session="", cwd=""):
    """(reason, matched) when a Workflow agent() call not on PRIOR_WORK_EXEMPT_ROLES, a lane start or a lane brief names no
    prior work it searched (rule spawn-searches-existing-builds), else None. A call that gets the hits block needs no line:
    an Agent or Task call, and a lane start or lane brief that guard_inject.lane_target names (hooks/guard_inject.py)."""
    unsearched = None
    for spawn in _brief_spawns(tool, tool_input):  # an Agent or Task call is one spawn; a Workflow agent() call is read as one
        unsearched = prior_work_agent_hit(SPAWN_TOOLS[0], spawn, PRIOR_WORK_EXEMPT_ROLES, transcript, session,
                                          line_checked=tool not in SPAWN_TOOLS)
        if unsearched:
            break
    if not unsearched:  # two plain bindings, so the refusal audit reads both reasons (an `or` it cannot read)
        unsearched = prior_work_lane_hit(tool, tool_input, transcript, session)
        if unsearched:
            from guard_inject import lane_target  # lazy: only a lane call with no standing line reaches it
            if lane_target(tool, tool_input, cwd):
                unsearched = None
    if not unsearched:
        return None
    return unsearched[1], unsearched[0]


def brief_destructive_check(tool: str, tool_input):
    """(reason, matched) when a brief of any writing role orders a discard of a working tree (rule
    brief-destructive-git), else None."""
    ordered = brief_destructive_hit(tool, tool_input)
    if not ordered:
        return None
    return BRIEF_DESTRUCTIVE_REASON, ordered


# A BRIEF NAMES NO DEAD STEP OR RULING (rule brief-dead-name, decision lane-brief-from-step). An Agent, Task or
# create_session brief with a whole `Step:` or `Ruling:` line (brief_from_step.named_ids) whose name the records do not
# hold is refused. A doubt passes. Only a read that worked can say a name is dead: the record branch and main are
# fetched once before refusing, and a failed fetch or read passes. A `Lane brief:` slug is never judged. A blind, refuter or audit brief is not judged.
# Cost: none for a brief with no such line. Else git reads; when the step or ruling store lacks a name, a fetch of the
# record branch, reads of the shared checkouts, a fetch of the pointer's, and then one search of the other records for a
# ruling name. No file written, no process kept.
BRIEF_DEAD_NAME_REASON = (
    "This brief's `%s` line names `%s`, which %s does not hold (fetched just now). The closest real name is `%s`. "
    "Correct the line, or drop it: work with no roadmap step writes `Step: none`. (decision lane-brief-from-step)")


def _known_names(root, ref, steps, rulings):
    """(step slugs, ruling ids and aliases) the records hold, each None when it was not asked for, cannot be read or
    holds nothing."""
    import ruled_store  # lint/, on the path once brief_from_step is loaded
    held_steps = ruled_store.step_slugs(root, ref) if steps else None
    held = ruled_store.ruling_names(root, ref, rulings) if rulings else None
    return held_steps or None, held or None


# A line whose label names a repo, a checkout or a worktree, such as `PR, head and checkout:`.
REPO_LINE = re.compile(r"(?im)^[\s>*-]*([^:\n]{0,40}?\b(?:repo|repository|checkout|worktree)\b[^:\n]{0,40}):\s*(.*)$")
PATH_WORD = re.compile(r"(?<![\w./-])(?:~|/|[A-Za-z]:[\\/])[^\s,;`'\"()]*")


def _names_another_repo(prompt, root):
    """True when a repo, checkout or worktree line of the brief may name a repo other than the one at `root`, whose
    records cannot judge its names. A line that cannot be told apart counts."""
    from guard_inject import _repo_root  # lazy: a later family
    own = (checkout_repo(root) or "").lower()
    for label, rest in REPO_LINE.findall(prompt):
        if re.search(r"(?i)\b(?:checkout|worktree)\b", label):
            paths = [os.path.expanduser(found.rstrip(".:")) for found in PATH_WORD.findall(rest)]
            if not paths:
                return True
            for path in paths:
                there = _repo_root(path) if os.path.isdir(path) else None
                if not there or (there != root and (checkout_repo(there) or "").lower() != (own or None)):
                    return True
            continue
        words = rest.replace("`", " ").split()
        value = words[0].strip("\"'.,;()").lower().removesuffix(".git") if words else ""
        if not own or value not in (own, own.rsplit("/", 1)[-1]):
            return True
    return False


# A repo named outside those lines: a path, a GitHub URL, or a bare `owner/name`.
UP_PATH_WORD = re.compile(r"(?<![\w./-])\.\./[^\s,;`'\"()]*")
REPO_URL = re.compile(r"(?i)github\.com[:/]([\w-]+/[\w.-]+)")
REPO_WORD = re.compile(r"(?<![\w./~\\:#@-])([A-Za-z0-9][A-Za-z0-9-]{0,38})/([\w.-]+)(?![\w/\\-])")
NOT_OWNERS = ("origin", "lane", "claude", "archive", "refs", "feat", "feature", "fix")  # how a branch name starts
FILE_END = re.compile(r"(?i)\.(?:py|md|json|ya?ml|toml|txt|sh|[jt]sx?|swift|html|css)$")


def _mentions_another_repo(prompt, root):
    """True when a path, a GitHub URL or an `owner/name` word anywhere in the brief may name a repo that is neither the
    one at `root` nor the shared home, whose records are read anyway. A doubt counts."""
    from guard_inject import _repo_root  # lazy: a later family
    home = _shared_home()
    shared = [os.path.realpath(repo) for repo in settings_roots() + ([home] if home else [])]
    known = {(checkout_repo(repo) or "").lower() for repo in [root] + shared} - {""}
    for found in PATH_WORD.findall(prompt) + UP_PATH_WORD.findall(prompt):
        path = os.path.join(root, os.path.expanduser(found.rstrip(".:")))
        there = _repo_root(path)
        if there is None:  # a path that is not on this machine may be in a repo elsewhere
            if len([part for part in found.split("/") if part]) > 1 and not os.path.exists(path):
                return True
        elif there != os.path.realpath(root) and there not in shared \
                and (checkout_repo(there) or "").lower() not in known:
            return True
    words = REPO_URL.findall(prompt)
    for owner, name in REPO_WORD.findall(prompt):
        name = name.rstrip(".")
        if name and owner.lower() not in NOT_OWNERS and not FILE_END.search(name) \
                and re.search("[A-Za-z]", owner) and re.search("[A-Za-z]", name) \
                and not os.path.exists(os.path.join(root, owner)):
            words.append(owner + "/" + name)
    return any(word.rstrip(".").lower().removesuffix(".git") not in known for word in words)


def _shared_home():
    """The claude-settings folder that holds the records every repo shares: the pointer checkout, else the folder this
    guard runs from. None when that folder is neither a clone nor a copy of claude-settings, so it holds none."""
    home = pointer_checkout() or os.path.dirname(lint_dir())
    marks = (".git", os.path.join("docs", "children.txt"))
    return home if any(os.path.exists(os.path.join(home, mark)) for mark in marks) else None


def _record_rulings(repo, name):
    """The ruling names the record branch of `repo` and its main hold, or None when they cannot be read or hold none."""
    import ruled_store  # lint/, on the path once brief_from_step is loaded
    ref, why = ruled_store.store_ref(repo)
    return None if why else ruled_store.ruling_names(repo, ref, [name]) or None


def _shared_holds_step(root, name):
    """True when the shared home's record branch holds the step `name`, or its steps cannot be read, since a doubt
    passes. False when no other shared home is found."""
    import ruled_store  # lint/, on the path once brief_from_step is loaded
    home = _shared_home()
    if not home or home == root:
        return False
    ref, why = ruled_store.store_ref(home)
    held = None if why else ruled_store.step_slugs(home, ref)
    return held is None or name in held


def _is_record_name(root, name):
    """True when `name` is a decision, a rule or a ruling that the repo at `root`, the pointer checkout or the guard's
    own folder holds, or a guard rule id. So does a name when no shared home is found, its rulings cannot be read, or
    any read fails, since a doubt passes."""
    try:
        import layout  # lint/layout.py, the home of the record paths
        import rule_audit
        import ruled_store
        own = os.path.dirname(lint_dir())
        for repo in [root] + settings_roots():
            for folder in layout.candidates(repo, "decisions"):
                record = "%s/%s.md" % (folder, name)
                if os.path.isfile(os.path.join(repo, record)) or ruled_store.ref_holds(repo, ruled_store.MAIN_REF, record):
                    return True
            at_main = ["CLAUDE.md", ".claude/CLAUDE.md"]
            for folder in (".claude/rules", "output-styles"):
                at_main += ruled_store.ref_files(repo, ruled_store.MAIN_REF, folder)
            texts = list(ruled_store.blob_texts(repo, ruled_store.MAIN_REF, at_main, hang=silence_window()).values())
            on_disk = [os.path.join(repo, "CLAUDE.md"), os.path.join(repo, ".claude", "CLAUDE.md")]
            on_disk += glob.glob(os.path.join(repo, "output-styles", "*.md"))
            on_disk += glob.glob(os.path.join(repo, ".claude", "rules", "**", "*.md"), recursive=True)
            for path in on_disk:
                if os.path.isfile(path):
                    texts.append(rule_audit.read(path))
            if any(name in rule_audit.claude_md_anchors(text) for text in texts):
                return True
            if name.lower() in {held.lower() for held in _record_rulings(repo, name) or ()}:
                return True
        if name in rule_audit.emitted_rule_ids(own):
            return True
        home = _shared_home()
        return not home or _record_rulings(home, name) is None
    except Exception:
        return True


def _fetch_record(repo, ref):
    """True when one fetch brought the tracking refs of the record branch `ref` in `repo`, and of main, up to date."""
    remote, _, branch = ref.partition("/")
    # The refspec names the tracking ref, which a single-branch clone's own refspec would leave as it was.
    refspec = "+refs/heads/%s:refs/remotes/%s/%s" % (branch, remote, branch)
    # A pattern, so a remote with no main does not fail the fetch.
    main = "+refs/heads/main*:refs/remotes/%s/main*" % remote
    return fetch_remote(repo, remote, hang=silence_window(), branches=(branch, refspec, main))


def brief_dead_name_check(tool: str, tool_input, cwd: str = ""):
    """(reason, matched) when an Agent, Task or create_session brief names a step or ruling that does not exist (rule
    brief-dead-name), else None."""
    from guard_rule9 import SPAWN_TOOLS  # lazy: a later family
    prompt = tool_input.get("prompt") if isinstance(tool_input, dict) else None
    if (tool not in SPAWN_TOOLS and tool != CREATE_SESSION_TOOL) or not isinstance(prompt, str) \
            or ("Step:" not in prompt and "Ruling:" not in prompt):
        return None
    from guard_inject import _repo_root, exempt_brief, other_repo_start  # lazy: a later family
    role = spawn_role_of(tool_input) if tool in SPAWN_TOOLS else ""
    if exempt_brief(prompt, role, (REFUTER_ROLE,)):
        return None
    scripts = os.path.join(os.path.dirname(lint_dir()), "skills", "project-ops", "scripts")
    if scripts not in sys.path:
        sys.path.append(scripts)
    import brief_from_step
    steps, rulings = brief_from_step.named_ids(prompt)
    if not steps and not rulings:
        return None
    root = _repo_root(cwd)
    # The records read are this checkout's, so a start on another repo has none to judge its names by here.
    if not root or (tool == CREATE_SESSION_TOOL and other_repo_start(tool_input, cwd)) \
            or _names_another_repo(prompt, root):
        return None
    try:
        ref = brief_from_step.default_ref(root)
    except brief_from_step.NoStep:
        return None

    def first_dead(search=False):
        """(line, name, place, held names) of the first dead name, or None. With `search` False a ruling the store lacks
        counts as dead with no look through the other records: that search is the slow read (_is_record_name), so it
        runs once, after the fetches. A record read stopped as hung gives None: a doubt passes."""
        import ruled_store  # lint/, on the path once brief_from_step is loaded
        try:
            held_steps, held_rulings = _known_names(root, ref, steps, rulings)
            if held_steps is not None:  # a step file is read by its exact name
                for name in steps:
                    if name not in held_steps and not _shared_holds_step(root, name):
                        return "Step:", name, "the record of steps on " + ref, held_steps
            if held_rulings is not None:  # a ruling id matches in any case, as the brief printer matches it
                folded = {h.lower() for h in held_rulings}
                for name in rulings:
                    if name.lower() not in folded and not (search and _is_record_name(root, name)):
                        return "Ruling:", name, "the ruling store of %s or main" % ref, held_rulings
            return None
        except ruled_store._nowindow.ChildHung:
            return None

    # A repo with no record branch here holds nothing to judge by, so it starts no fetch.
    if first_dead() is None or _mentions_another_repo(prompt, root) or not _fetch_record(root, ref):
        return None
    if first_dead() is None:
        return None
    home = _shared_home()
    if home and home != root and checkout_repo(home):  # a shared record may be newer than the home's last fetch
        import ruled_store
        shared, why = ruled_store.store_ref(home)
        if why or not _fetch_record(home, shared):
            return None
    found = first_dead(search=True)
    if found is None:
        return None
    line, name, place, held = found
    closest = difflib.get_close_matches(name, sorted(held), n=1, cutoff=0)[0]
    return BRIEF_DEAD_NAME_REASON % (line, name, place, closest), name


def hit(call):
    """Refuse a start that names a dead step or ruling (rule brief-dead-name)."""
    dead = brief_dead_name_check(call.tool, call.tool_input, call.cwd)
    if dead:
        refuse(call.tool, "deny", "brief-dead-name", dead[0], dead[1][:120])


def spawn_brief_hits(tool_input, transcript, tool: str = "Agent", session: str = "") -> list:
    """[(rule, reason, matched)] for each brief check an Agent or Task call breaks, in judge order, or []. The three
    checks above are the one home, read by judge() (which refuses on the first hit, each at its own literal-id site)
    and by the brief printer, so a printed brief is one the guard lets through. An override lifts each: the owner may
    mean the brief as it stands."""
    hits = []
    for rule, found in (("brief-claim-has-probe", brief_claim_check(tool, tool_input)),
                        ("spawn-searches-existing-builds", spawn_search_check(tool, tool_input, transcript, session)),
                        ("brief-destructive-git", brief_destructive_check(tool, tool_input))):
        if found:
            hits.append((rule, found[0], found[1][:120]))
    return hits
