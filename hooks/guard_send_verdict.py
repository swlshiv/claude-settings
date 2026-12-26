"""The guard's send-verdict family: a send that forecasts what a check will do needs the check's run this turn, or a cite.

guard.py is the only entry point, and it runs `hit(call)` for every judged call and `shell_hit(call)` for every shell
call, in _FAMILY_MODULES order (decision guard-split-by-family). Other files reach these names through `guard`.

Rule index:

  verdict-claim-needs-run
      deny. A send (SendMessage, mcp__ccd_session_mgmt__send_message, mcp__claude-code-remote__send_message, or a Bash or
      PowerShell `mail send`) whose text forecasts a check's verdict, such as "CI will pass." or "The guard will refuse
      it.", unless the claim is backed. The text is read only through hooks/send_text.py `send_texts`, the one reader of
      what a call sends. A claim is backed by a cite, `(test path::name)` when `name` is defined in that file at head and
      `(read path)` when the claim names that file, or by a Bash call of this turn that runs a file the claim names: a
      runner (python, pytest, node, a shell) over the file, its pytest node id or its module name, or the file itself, with a
      `verdict` or `compile-queue run [--]` wrapper before it. A read, a cat and a py_compile of the file
      are no run. A claim that names no file, such as one about a pull request number, only a cite backs. A sentence is a
      claim when a forecast word is followed by a verdict verb that acts on it, this, them, the send, the change or a PR
      (or a passive verb) and a check is the actor; a question, an ask word, a directive ("so that", "make sure"), a spec "should ... when", a quote, a blockquote, a fence, a code span that quotes text and a past
      tense are no claim; a code span that holds only a check word (`CI`) is the subject. A transcript that cannot be read allows with one stderr line. An override lifts it. There is no
      model call. (decision claims-carry-backing)

Cost: a send with no forecast word and verdict word costs two regex passes: no import, no process, no transcript read.
A send with both imports lint/stale_cites.py. Each cite to a file costs one `git show`. A claim that names a file and has
no backing cite reads this turn's records once. Nothing is written but a refusal's guard.log line.
"""
# INSTALL_ID = "uninstalled"
import os
import re
import sys

import shared_names
from shared_names import SHELL_TOOLS
from guard_core import ASSIGNMENT, basename, refuse, resolve_command, segment_tokens, split_segments
from send_text import send_texts

RULE = "verdict-claim-needs-run"
CITE = "(decision claims-carry-backing, a forecast of a check's verdict needs its run or a cite)"
REMEDY = ("this message forecasts what a check will refuse, block, catch, flag, fail, allow or pass, and the turn did "
          "not run it. Run the check first, and name the file in the sentence (outside any cite) so the run backs it, or add a "
          "backing cite at head: `(test path::name)`, where the file defines that name, or `(read path)`, where the file "
          "is one the claim names (named in the sentence, outside the cite). Or drop the forecast.")
MATCH_MAX = 120  # most characters of the claim the refusal logs # time-pinned-ok: only sets how much of the claim the refusal log keeps, it changes what a person reads

# The words of a verdict claim: a sentence holds one of each list, whole words in any case. Past tense ("refused") is no
# forecast.
FORECAST_WORDS = ("will", "would", "should", "won't", "'ll")
VERDICT_WORDS = ("refuse", "block", "deny", "catch", "reject", "flag", "fail", "allow", "pass", "let through")
PASSIVE_WORDS = ("refused", "blocked", "denied", "caught", "rejected", "flagged", "failed", "allowed", "passed",
                 "let through")
SUBJECT_WORDS = ("check", "checks", "guard", "guards", "hook", "hooks", "test", "tests", "rule", "rules", "CI")
# What the verdict verb acts on. "will catch OSError" acts on an error class, so it forecasts no verdict.
OBJECTS = r"(?:it|this|that|them|the send|the change|(?:the |a )?PRs?)\b"
# A bare verb ("The test will fail.") counts only when it ends its sentence or clause, or an open paren or closing
# emphasis follows: "will fail on the old code" and "will catch OSError" are no claim.
NO_OBJECT_END = r"(?=\s*(?:[.!?,;:(]|[*_]+(?!\w)|\s[-–—]\s|$))"
ADVERBS = ("probably", "still", "also", "never", "then", "definitely", "likely", "surely", "certainly", "just", "now",
           "again", "always", "only", "really", "even", "already", "ever", "simply", "clearly")
# A pronoun between a subject word and the forecast word is the actor: "when the test passes I will pass it".
# copy-of: lint/_clause.py: a subset of its _PRONOUNS; the import is no fit: it would load lint/_clause.py for every send, against this module's no-import cost line, and its list adds "there" and "here", which are no actor of a forecast
ACTOR_PRONOUNS = ("i", "you", "we", "they", "he", "she", "it")
# "Verify the check will pass it" asks for the run and claims nothing.
ASK_WORDS = ("whether", "if", "verify", "confirm", "prove", "probe", "find out", "unknown")
# A wh-word asks only in a sentence that ends in "?" and comes before the actor: "Which check will fail?".
WH_WORDS = ("which", "what")
ACTOR_ARTICLES = ("the", "a", "an")  # an ask word right after one is a modifier of the actor ("The verify hook")
SHORT_QUESTION_WORDS = 6  # a question this short after a wh-clause finishes that clause's question

# A command word that runs a file's text, and the python -m modules that only read it.
RUNNERS = re.compile(r"python[\d.]*|py|pytest|py\.test|node|bash|sh|zsh")
RUN_WRAPPERS = ("verdict", "compile-queue", "run")
READ_ONLY_WORDS = ("py_compile", "compileall")


def _word_re(word):
    """One listed word: whole word, any case. A contraction tail such as 'll follows a word character."""
    return (r"(?<=\w)" + re.escape(word) + r"\b") if word.startswith("'") else (r"\b" + re.escape(word) + r"\b")


def _any_re(words):
    return "(?:" + "|".join(_word_re(w) for w in words) + ")"


def _has_word(text, words):
    return re.search(_any_re(words), text, re.I) is not None


_FORECAST = re.compile(_any_re(FORECAST_WORDS), re.I)
_ACTIVE = "|".join(re.escape(w) for w in VERDICT_WORDS if " " not in w)
# What follows a forecast word: up to two of `not` and an adverb, then an active verb and its object, `let OBJ through`,
# or a passive verb. It is matched at the forecast word's end, so each forecast word of a sentence is read.
_PREDICATE = re.compile(
    r"(?:\s+(?:not|%s|[a-z]+ly)\b){0,2}\s+(?:(?:%s)\s+%s|(?:%s)%s|let\s+%s\s+through\b|(?:be|get)\s+(?P<passive>%s)\b)" % (
        "|".join(ADVERBS), _ACTIVE, OBJECTS, _ACTIVE, NO_OBJECT_END, OBJECTS, "|".join(re.escape(w) for w in PASSIVE_WORDS)),
    re.I)
_BY = re.compile(r"\s+by\s+", re.I)
_CLAUSE_END = re.compile(r"[,;:](?=\s|$)|\s[-–—]\s")
_LET_ANY = re.compile(r"\blet\s+(?:\w+\s+){1,2}through\b", re.I)  # "let it through": the verb split by its object
_BULLET = re.compile(r"\s*(?:[-*+]\s|\d+[.)]\s|#|>)")
_QUOTE_ROW = re.compile(r"\s*>")  # a blockquote row quotes another's text, as in guard_search_claim.py: a mention, no claim
# A directive asks for a forecast to hold ("Add a test so that the guard will refuse it.", "Please make sure CI will pass."),
# so the forecast word in its clause claims nothing.
_DIRECTIVE = re.compile(r"\b(?:so\s+that|such\s+that|in\s+order\s+that|make\s+sure|makes\s+sure|make\s+certain|"
                        r"to\s+ensure|ensures?|ensuring)\b", re.I)
# "should ... when the file is missing": a spec sentence states a rule for a case, not what a check did or will do.
_CONDITION = re.compile(r"\s+(?:when|whenever|if|unless|once|until)\b", re.I)
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_SUBJECTS = {w.lower() for w in SUBJECT_WORDS if w != "CI"}  # CI counts only in capitals
# A word joined by a hyphen is a compound noun ("The unknown-reads check"), so it asks nothing; "re-" still asks.
_ASK = re.compile(r"(?<![\w-])(?:re-)?(?:%s)(?![\w-])" % "|".join(w.replace(" ", r"\s+") for w in ASK_WORDS), re.I)
_ARTICLE_BEFORE = re.compile(_any_re(ACTOR_ARTICLES) + r"\s+$", re.I)
# A clause that opens with one of these auxiliaries and modals, in a question that ends in "?", is a yes/no question. The ten
# words repeat lint/_clause.py `_DO`, `_MODALS` and `_BE` on purpose (an import would load it on every guard call); a test pins them.
_OPENER = re.compile(r"\b(?:do|does|did|would|could|will|can|is|are|should)\b", re.I)
_WH = re.compile(_any_re(WH_WORDS), re.I)
_UNKNOWN_LABEL = re.compile(r"\bunknown\s*$", re.I)  # "Unknown: the check will refuse it" reports a read that did not run


def _straight(text):
    return text.replace("’", "'")


def _bare(token):
    """A token cut of the marks around its word: parens, quotes, bold, end punctuation and a possessive 's."""
    word = token.strip("()[]{}\"'`*.,:;!?")
    return word[:-2] if word.endswith("'s") else word


def is_path(word, stale_cites):
    return ("." in word.split("/")[-1] or "/" in word) and stale_cites.SOURCE.match(word) is not None


def has_subject(tokens, stale_cites):
    """True when a token names a check: a subject word, a PR by number (no file to match, so only a cite backs it) or a
    source file path. A token is compared whole, so "test-author" is no "test"."""
    words = [_bare(t) for t in tokens]
    for index, word in enumerate(words):
        following = words[index + 1] if index + 1 < len(words) else ""
        if word.lower() in _SUBJECTS or word == "CI" or is_path(word, stale_cites) or re.fullmatch(r"PRs?#\d+", word) \
                or (word in ("PR", "PRs") and re.fullmatch(r"#?\d+", following)):
            return True
    return False


def split_clause(prefix):
    """(head, clause) of the text before a forecast word: the clause it sits in, and what comes before that clause."""
    ends = list(_CLAUSE_END.finditer(prefix))
    return (prefix[:ends[-1].start()], prefix[ends[-1].end():]) if ends else ("", prefix)


def is_ask(prefix, stale_cites, question=False):
    """True when the forecast that ends `prefix` is asked, not claimed: its clause holds an ask word with no article
    right before it, the text before the clause ends in an "Unknown:" label, or `question` (a "?" ends the sentence) and
    the clause opens with an auxiliary or modal, or holds a wh-word before the actor."""
    head, clause = split_clause(prefix)
    asked = any(_ARTICLE_BEFORE.search(clause[:word.start()]) is None for word in _ASK.finditer(clause))
    bullet = _BULLET.match(clause)
    opener = _OPENER.match(clause[bullet.end() if bullet else 0:].replace("*", "").lstrip())
    return asked or _DIRECTIVE.search(clause) is not None or _UNKNOWN_LABEL.search(head) is not None \
        or (question and (opener is not None
                          or any(has_subject(clause[wh.end():].split(), stale_cites) for wh in _WH.finditer(clause))))


def actor_before(prefix, stale_cites):
    """True when the actor of the forecast word that ends `prefix` is a check: a subject in the last three words of its
    clause. A pronoun stops the read, since it is the actor."""
    window = []
    for token in reversed(split_clause(prefix)[1].split()[-3:]):
        if _bare(token).lower() in ACTOR_PRONOUNS:
            break
        window.insert(0, token)
    return has_subject(window, stale_cites)


def actor_after_by(rest, stale_cites):
    """True when a passive verb's actor is a check: `rest` opens with `by` and a subject sits in the three words after it."""
    by = _BY.match(rest)
    return bool(by) and has_subject(_CLAUSE_END.split(rest[by.end():])[0].split()[:3], stale_cites)


def opens_wh_question(sentence, following, stale_cites):
    """True when `sentence` opens with a wh-word and a check word and `following` is a short question: one question
    that a full stop split in two."""
    words = sentence.split()
    opener = _WH.match(_bare(words[0])) if words else None
    return bool(opener) and len(words) > 1 and has_subject(words[1:2], stale_cites) \
        and following.rstrip().endswith("?") and len(following.split()) <= SHORT_QUESTION_WORDS


def is_verdict_claim(sentence, stale_cites, following=""):
    """A forecast about a check's verdict, read as a sentence. A subject word elsewhere, as in "I will block it until the
    check is green", is no actor. `following` is the next sentence, which may finish a question this one starts."""
    sentence = _straight(sentence)
    split_question = opens_wh_question(sentence, _straight(following), stale_cites)
    for modal in _FORECAST.finditer(sentence):
        verb = _PREDICATE.match(sentence, modal.end())
        if not verb:
            continue
        prefix = sentence[:modal.start()]
        if modal.group(0).lower() == "should" and _CONDITION.match(sentence, verb.end()):
            continue
        # A "?" after the forecast word ends the question that holds it, whatever closing mark or quote follows.
        if is_ask(prefix, stale_cites, "?" in sentence[modal.end():] or split_question):
            continue
        if actor_after_by(sentence[verb.end():], stale_cites) if verb.group("passive") else actor_before(prefix, stale_cites):
            return True
    return False


def prose_units(message, stale_cites):
    """The message's prose outside code fences and blockquotes, as paragraphs: the lines of one are joined with a space, so a claim split
    across lines reads whole. A blank line, a fence, a list bullet or a heading starts a new unit."""
    rows = message.split("\n")
    fenced = stale_cites.fenced_lines(rows)
    units, current = [], []
    for number, row in enumerate(rows, 1):
        quoted = _QUOTE_ROW.match(row) is not None
        if number in fenced or quoted or not row.strip() or (current and _BULLET.match(row)):
            if current:
                units.append(" ".join(current))
            current = []
        if number not in fenced and not quoted and row.strip():
            current.append(row.strip())
    if current:
        units.append(" ".join(current))
    return units


def blank_mentions(unit, stale_cites):
    """`unit` with quoted text and code spans blanked, as fenced text is: a forecast quoted is a mention, not a claim. A
    bare file path stays, since it may be the claim's subject or the file a run must name."""
    def blank(match):
        inner = match.group(0).strip("`\"“”")
        return match.group(0) if stale_cites.PATH_SPAN.match(inner) or is_path(inner, stale_cites) else " "

    def blank_span(match):
        # A span that holds only a check word is a styled subject ("`CI` will pass."), so it is read as the word.
        inner = match.group(0).strip("`").strip()
        return inner if inner == "CI" or inner.lower() in _SUBJECTS else blank(match)
    return stale_cites.MENTION.sub(blank, stale_cites.CODE_SPAN.sub(blank_span, unit))


def verdict_claims(message, stale_cites):
    """The sentences of `message` that forecast a verdict, outside code fences."""
    message = _straight(message)
    claims = []
    for unit in prose_units(message, stale_cites):
        sentences = []
        for sentence in _SENTENCE_END.split(blank_mentions(unit, stale_cites)):
            # A cite written after the full stop, "CI will pass. (test path::name)", belongs to the claim before it.
            if sentences and sentence.startswith("("):
                sentences[-1] += " " + sentence
            else:
                sentences.append(sentence)
        claims += [s for i, s in enumerate(sentences)
                   if is_verdict_claim(s, stale_cites, sentences[i + 1] if i + 1 < len(sentences) else "")]
    return claims


def strip_cites(sentence, stale_cites):
    """`sentence` with each cite cut out: a paren group stale_cites.paren_cites reads whose kind is a premise kind or
    `test`. Any other group stays, so "The guard (hooks/guard.py)" still names its file."""
    cites = {c for c in stale_cites.paren_cites(sentence)
             if stale_cites.cite_kind(c)[0] in stale_cites.PREMISE_KINDS or stale_cites.cite_kind(c)[0] == "test"}
    return stale_cites.PAREN_GROUP.sub(
        lambda group: " " if group.group(1).replace("`", "").strip() in cites else group.group(0), sentence)


def named_files(sentence, stale_cites):
    """The file paths a sentence names outside its cites, each cut of its `:line` or `::name` tail."""
    found = []
    for word in re.split(r"[\s,;()`]+", strip_cites(sentence, stale_cites)):
        word = word.rstrip(".:")
        if is_path(word, stale_cites):
            found.append(re.split(r"::?\d*", word, maxsplit=1)[0])
    return found


def file_at_head(cwd, path):
    """The text of `path` at HEAD of the repo at `cwd`, or None when it is no file there: one git process."""
    import git_reads
    done = git_reads._git(cwd or ".", "show", "HEAD:" + path)
    return done.stdout if done is not None and done.returncode == 0 else None


def defines_name(text, name, stale_cites):
    """True when `name` is defined in `text`: a def, class or constant for Python (by the AST), else a whole-word match."""
    line = stale_cites.defined_line(text, name)
    return line > 0 if line is not None else re.search(r"\b%s\b" % re.escape(name), text) is not None


def cite_backs(sentence, cwd, stale_cites):
    """True when a paren cite of `sentence` backs it. A `test path::name` cite backs it when `name` is defined in the
    file at head. A `read path` cite backs it when the file at head is one the claim names."""
    bare = strip_cites(sentence, stale_cites)
    for cite in stale_cites.paren_cites(sentence):
        kind, rest = stale_cites.cite_kind(cite)
        path = stale_cites.backing_path(kind, rest)
        if not path or kind not in ("test", "read"):
            continue
        text = file_at_head(cwd, path)
        if text is None:
            continue
        if kind == "test" and defines_name(text, rest.split("::")[-1], stale_cites):
            return True
        if kind == "read" and path in named_files(bare, stale_cites):
            return True
    return False


def word_files(word):
    """The file names a command word can stand for: the word cut of a pytest `::name` tail, and a dotted module name
    (`hooks.test_guard`) read as its file."""
    word = word.split("::")[0]
    names = [word]
    if "/" not in word and re.fullmatch(r"[A-Za-z_]\w*(?:\.\w+)+", word):
        names.append(word.replace(".", "/") + ".py")
    return names


def run_words(tokens):
    """(assignments, words): the program a tokenized segment runs, with its arguments, less each wrapper ahead of it
    (guard_core.resolve_command's and RUN_WRAPPERS), and the `VAR=value` words that stood among those wrappers. The one
    home of the wrapper strip: runs_file and hooks/guard_verified.py read it."""
    assignments, words = [], list(tokens)
    while words:
        index = resolve_command(words)
        if index is None:
            return assignments + [w for w in words if ASSIGNMENT.match(w)], []
        assignments += [w for w in words[:index] if ASSIGNMENT.match(w)]
        words = words[index:]
        if basename(words[0]) not in RUN_WRAPPERS:
            break
        while words and basename(words[0]) in RUN_WRAPPERS:
            words = words[1:]
        while words and words[0] == "--":  # `compile-queue run -- python3 file`: the `--` ends the wrapper's flags
            words = words[1:]
    return assignments, words


def runs_file(command, files):
    """True when a segment of `command` runs one of `files`: a runner word over it, or the file itself as the program. A
    cat, a Read-like command and `python -m py_compile` name the file and run nothing."""
    for segment in split_segments(command):
        words = run_words(segment_tokens(segment) or [])[1]
        if not words or any(w in READ_ONLY_WORDS for w in words):
            continue
        named = any(n == f or n.endswith("/" + f) or basename(n) == basename(f)
                    for w in words for n in word_files(w) for f in files)
        if named and (RUNNERS.fullmatch(basename(words[0])) or any(basename(words[0]) == basename(f) for f in files)):
            return True
    return False


def turn_commands(transcript_path):
    """The shell commands of the current turn, read by lint/_transcript.py (the one turn reader). Raises OSError."""
    import _transcript
    _, turn = _transcript.read_turn(transcript_path)
    return [str((use.get("input") or {}).get("command", "")) for rec in turn for use in _transcript.tool_uses(rec)
            if use.get("name") in SHELL_TOOLS]


def _stale_cites():
    """lint/stale_cites.py, the one home of what a cite and a source path look like. The guard runs with hooks/ alone on
    the path."""
    lint = os.path.join(shared_names.install_root(os.path.dirname(os.path.abspath(__file__))), "lint")
    if lint not in sys.path:
        sys.path.append(lint)
    import stale_cites
    return stale_cites


def problem(call, text):
    """The first unbacked claim of `text`, or None. A claim a cite backs, or that names a file this turn ran, is backed."""
    text = _straight(text)  # a curly apostrophe ("won’t", "guard’ll") is read like a straight one before the gate
    if not (_has_word(text, FORECAST_WORDS) and (_has_word(text, VERDICT_WORDS + PASSIVE_WORDS) or _LET_ANY.search(text))):
        return None
    stale_cites = _stale_cites()
    commands = None
    for sentence in verdict_claims(text, stale_cites):
        if cite_backs(sentence, call.cwd, stale_cites):
            continue
        files = named_files(sentence, stale_cites)
        if files and commands is None:
            path = call.payload.get("transcript_path")
            try:
                commands = turn_commands(path) if path else []
            except OSError as exc:
                print("verdict claim check unknown: transcript unreadable (%s)" % exc.__class__.__name__, file=sys.stderr)
                return None
        if not any(runs_file(command, files) for command in commands or ()):
            return sentence
    return None


def verdict_hit(call):
    """Refuse a send whose text forecasts a check's verdict with no run this turn and no cite. See the rule index."""
    for text in send_texts(call.payload):
        claim = problem(call, text)
        if claim:
            refuse(call.tool, "deny", "verdict-claim-needs-run", REMEDY + " " + CITE, " ".join(claim.split())[:MATCH_MAX])


def hit(call):
    if call.tool not in SHELL_TOOLS:
        verdict_hit(call)


def shell_hit(call):
    verdict_hit(call)
