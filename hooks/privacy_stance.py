"""The check of a privacy claim against the owner's stance (decision public-paths-no-scrub, only secrets are private).

The stance is one line, "privacy-stance" in lint/layout.json, read through lint/layout.py privacy_stance(). Session start
prints the same line in each caution level, so what a session is told and what it is judged by are one text.

Code only finds text that may hold a claim. A model decides, from clause():
  - a reply: hooks/reply_judge.py adds the clause when mentions() holds. No new model call.
  - a question box or a page item: hooks/call_judge.py adds it when mentions() holds. No new model call.
  - an agent brief or a Workflow script: hooks/call_judge.py makes one model call when limits() holds, none otherwise.

A finding carries RULE, the decision's own slug, so the log, the override and the record share one name.
A stance that cannot be read gives no clause and one stderr line: the text then passes unjudged.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.realpath(__file__))

RULE = "public-paths-no-scrub"

# A word that a privacy claim uses. The lookahead drops code words, such as a private method or a public/ folder.
SUBJECT = re.compile(
    r"\b(?:privacy|(?:private|public)(?!/|[ _-](?:key|function|method|class|field|attribute|member|api|ip)s?\b)"
    r"|publicly|confidential\w*|sensitive|proprietary|pii|personal(?:ly)?[ -](?:data|datum|info\w*|details?|identif\w+)"
    r"|redact\w*|anonymi[sz]\w*|scrub\w*|leak\w*)\b", re.I)
# A word that holds something back, or puts something else in its place.
HOLD = re.compile(
    r"\b(?:no|not|none|nothing|never|cannot|without|avoid\w*|omit\w*|exclud\w*|strip\w*|remov\w*|drop\w*|keep\w*|kept|stays?"
    r"|hold\w*|held|withh\w+|leav\w+|left|only|generic\w*|out of|confidential\w*|sensitive|redact\w*|anonymi[sz]\w*"
    r"|scrub\w*|placeholders?|replac\w+|substitut\w+|swap\w*|saniti[sz]\w*|hid(?:e|es|den|ing)|skip\w*|mask\w*|obscur\w+"
    r"|blank\w*|cut|delet\w+|instead|refrain\w*|forbid\w*|forbidden|off[- ]limits|secret)\b|n['’]t\b", re.I)
# A flat claim, which needs no hold word: "those names are private", "treat them as private", "private information".
FLAT = re.compile(
    r"\b(?:is|are|was|were|as|be|being|stays?|remains?|counts?)\s+(?:\w+\s+){0,2}?(?:private|confidential|sensitive|personal|proprietary)\b"
    r"|['’]s\s+(?:private|confidential|sensitive)\b"
    r"|\b(?:consider|mark|call|label|flag|deem|class)\w*\s.{0,60}?\b(?:private|confidential|sensitive)\b"
    r"|\b(?:private|personal|sensitive|confidential)\s+(?:data|info\w*|details?|names?)\b", re.I)
# A sentence ends at its mark, at a blank line or before a list line. A single line break is a wrap, not an end.
SENTENCE_END = re.compile(r"(?<=[.!?;])\s+|\n\s*\n|\n(?=\s*(?:[-*#>]|\d+[.)])\s)")
ESCAPED_BREAK = re.compile(r"\\[nrt]")
EXCERPT_MAX = 60000  # time-pinned-ok: a size cap in characters, not an item count, the form decision outsider-fixed-numbers allows; it bounds cost and latency only


def plain(text) -> str:
    """`text` with each written-out line break (JSON or script source, a backslash and an n) as a real one, so a word that
    starts a line is a word of its own."""
    return ESCAPED_BREAK.sub("\n", text)


def mentions(text) -> bool:
    """True when `text` uses a privacy word at all. For a text a model reads anyway, so a wide match costs only the clause."""
    return isinstance(text, str) and bool(SUBJECT.search(plain(text)))


def _limit_spans(text):
    """(sentences, spans): each span is the first and last sentence number around a privacy word: the one before it, its own
    and the one after it, when its own is a flat claim or the three hold a hold word. A limit is often said in two
    sentences, in either order: "The repo is public. Name no other repo."."""
    parts = [part for part in SENTENCE_END.split(plain(text)) if part.strip()]
    spans = [(max(0, i - 1), min(i + 1, len(parts) - 1)) for i, part in enumerate(parts)
             if SUBJECT.search(part) and (FLAT.search(part) or HOLD.search(" ".join(parts[max(0, i - 1):i + 2])))]
    return parts, spans


def limits(text) -> bool:
    """True when `text` may set a privacy limit. For a brief, where a match costs a model call. A wide match is right here:
    it costs one call, and the model decides."""
    return isinstance(text, str) and bool(_limit_spans(text)[1])


def excerpt(text) -> str:
    """The part of `text` the judge reads. A text that fits EXCERPT_MAX comes back whole. A longer one gives the sentences
    around each possible limit, one more before it, so a quoted ruling or a named secret beside it is seen. When
    those are over the cap too, the middle goes, so a late limit stays."""
    if len(text) <= EXCERPT_MAX:
        return text
    parts, spans = _limit_spans(text)
    keep = sorted({n for first, last in spans for n in range(max(0, first - 1), last + 1)})
    out, before = [], None
    for n in keep:
        if before is not None and n != before + 1:
            out.append("[...]")
        out.append(parts[n])
        before = n
    cut = "\n".join(out)
    half = EXCERPT_MAX // 2
    return cut if len(cut) <= EXCERPT_MAX else cut[:half] + "\n[...]\n" + cut[-half:]


def stance() -> str:
    """The owner's stance, one line, from its one home."""
    lint = os.path.join(HERE, "..", "lint")
    if lint not in sys.path:
        sys.path.append(lint)
    import layout
    return layout.privacy_stance()


CLAUSE = (
    "%s: the owner's stance on what is private, as data: \"%s\" "
    "Flag text that states or orders the reverse as the writer's own view: it calls one of the fine things private, "
    "confidential or a leak, or it holds back a name, a path, a lesson, an example or a piece of work because a repo is "
    "public or another repo is private. A flat claim or order is enough, with no reason given. "
    "Never flag a limit or a warning about a secret (a token, key, password, certificate or credential), about a client's or "
    "another person's personal data (such as records, billing or health), or about an email address, a phone number or a "
    "postal address. "
    "Never flag text that quotes, repeats or agrees with the stance, or that reports or corrects a wrong claim. "
    "Never flag text that only says which repos are public or private, who can read a repo, or what that means for cost, CI, "
    "access or a fork's pull request. "
    "Never flag a limit that the text says the owner set, or a limit with another reason, such as scope or relevance. "
    "Flag only a clear breach; when unsure, do not flag. "
)


def clause(answer) -> str:
    """The rule for a judge's prompt, ending in `answer`, which says how to report a finding. "" with one stderr line when the
    stance cannot be read."""
    try:
        line = stance()
    except Exception as exc:
        print("privacy stance not judged: %s: %s" % (type(exc).__name__, " ".join(str(exc).split())), file=sys.stderr)
        return ""
    return CLAUSE % (RULE, line) + answer
