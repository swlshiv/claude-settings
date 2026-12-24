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
CITE = "(decision public-paths-no-scrub, only secrets are private)"

# A word that a privacy claim uses. The lookahead drops code words, such as a private method or a public/ folder.
SUBJECT = re.compile(
    r"\b(?:privacy|(?:private|public)(?!/|[ _-](?:key|function|method|class|field|attribute|member|api|ip)s?\b)"
    r"|publicly|confidential\w*|sensitive|proprietary|pii|personal(?:ly)?[ -](?:data|datum|info\w*|details?|identif\w+)"
    r"|redact\w*|anonymi[sz]\w*|scrub\w*|leak\w*)\b", re.I)
# A word that holds something back.
HOLD = re.compile(
    r"\b(?:no|not|none|nothing|never|cannot|without|avoid\w*|omit\w*|exclud\w*|strip\w*|remov\w*|drop\w*|keep\w*|kept|stays?"
    r"|hold\w*|held|withh\w+|leav\w+|left|only|generic\w*|out of|confidential\w*|sensitive|redact\w*|anonymi[sz]\w*"
    r"|scrub\w*)\b|n['’]t\b", re.I)
SENTENCE_END = re.compile(r"(?<=[.!?;])\s+|\n+")
EXCERPT_MAX = 12000  # characters of a workflow script the judge reads; the clip bounds cost and latency only (unmeasured)


def mentions(text) -> bool:
    """True when `text` uses a privacy word at all. For a text a model reads anyway, so a wide match costs only the clause."""
    return isinstance(text, str) and bool(SUBJECT.search(text))


def _limit_spans(text):
    """(sentences, spans): each span is the first and last number of a sentence with a privacy word and its next one, when
    the two hold a hold word. Two sentences, since a limit is often said as "The repo is public. Name no other repo."."""
    parts = [part for part in SENTENCE_END.split(text) if part.strip()]
    spans = [(i, min(i + 1, len(parts) - 1)) for i, part in enumerate(parts)
             if SUBJECT.search(part) and HOLD.search(" ".join(parts[i:i + 2]))]
    return parts, spans


def limits(text) -> bool:
    """True when `text` may set a privacy limit. For a brief, where a match costs a model call."""
    return isinstance(text, str) and bool(_limit_spans(text)[1])


def excerpt(text) -> str:
    """The sentences of `text` around each possible limit, two before and one after, so a quoted ruling or a named secret
    beside the limit is seen. A text that fits EXCERPT_MAX comes back whole."""
    if len(text) <= EXCERPT_MAX:
        return text
    parts, spans = _limit_spans(text)
    keep = sorted({n for first, last in spans for n in range(max(0, first - 2), min(len(parts), last + 2))})
    out, before = [], None
    for n in keep:
        if before is not None and n != before + 1:
            out.append("[...]")
        out.append(parts[n])
        before = n
    return "\n".join(out)[:EXCERPT_MAX]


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
