"""The guard's verdict-claim family: a send that forecasts what a check will do needs the check's run this turn, or a cite,
and a commit whose `Verified:` line claims a pass needs that command's latest run not to be refused, failed or running.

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
      deny also: a `git commit` whose readable message holds a `Verified: <command> -> <verdict>` line (lint/check_red_run.py
      VERIFIED) with a verdict that opens with a pass word (PASS_VERDICT), when the latest run of a command it names, in
      this session's shell calls (an agent's own transcript), was refused, failed or is still running. A command matches
      by its argv and `VAR=x` assignments, less wrappers, redirects and the runner word; a bare name matches it at any
      path. A later successful call that names the script outside a read (`names_script`) clears an earlier failure,
      refusal or running run; for a `python3 -m <module>` claim, that is a run of the module with the same arguments,
      flags aside. A path under the call's cwd and its relative form are one path. It refuses only on positive evidence: no run found, a failure that cannot be pinned on the
      command (a chain or a pipe), a call that was refused and also holds a `git commit`, a command the committing call
      itself runs first, and a transcript that cannot be read all allow. Not seen: a run by another agent, and a run before the newest compaction. (decision
      verified-trailer)

Cost: a send with no forecast word and verdict word costs two regex passes: no import, no process, no transcript read.
A send with both imports lint/stale_cites.py. Each cite to a file costs one `git show`. A claim that names a file and has
no backing cite reads this turn's records once. A shell call with no `commit` in it costs one substring test. A commit
costs a parse of its segments, and reads its message file only for `-F <file>`. Only a message with a pass-claim
`Verified:` line reads the transcript, once, from the newest compaction on. No process starts for the commit rule.
Nothing is written but a refusal's guard.log line.
"""
# INSTALL_ID = "uninstalled"
import os
import re
import sys

import shared_names
from shared_names import SHELL_TOOLS
from guard_core import (ASSIGNMENT, basename, refuse, resolve_command, segment_tokens, split_segments, strip_heredoc_bodies,
                        strip_redirections)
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


def runs_file(command, files):
    """True when a segment of `command` runs one of `files`: a runner word over it, or the file itself as the program. A
    cat, a Read-like command and `python -m py_compile` name the file and run nothing."""
    for segment in split_segments(command):
        tokens = segment_tokens(segment)
        index = resolve_command(tokens) if tokens else None
        if index is None:
            continue
        words = tokens[index:]
        wrapped = False
        while words and basename(words[0]) in RUN_WRAPPERS:
            words, wrapped = words[1:], True
        while wrapped and words and words[0] == "--":  # `compile-queue run -- python3 file`: the `--` ends the wrapper's flags
            words = words[1:]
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


def _lint_on_path():
    """Put the lint folder on the path. The guard runs with hooks/ alone on it."""
    lint = os.path.join(shared_names.install_root(os.path.dirname(os.path.abspath(__file__))), "lint")
    if lint not in sys.path:
        sys.path.append(lint)


def _stale_cites():
    """lint/stale_cites.py, the one home of what a cite and a source path look like."""
    _lint_on_path()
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


# ------------------------------------------------------------------ the commit side: a `Verified:` pass needs its run
VERIFIED_REMEDY = ("This commit's `Verified:` line says `%s` passed, but its latest run in this session %s. Run it, wait for "
                   "the result, then commit. If it did not pass, write the verdict it gave, or `Verified: none: <reason>`. ")
VERIFIED_CITE = "(decision verified-trailer, a Verified line that names a refused, failed or still running check is stopped)"
VERIFIED_STATES = {"refused": "was refused and never ran", "failed": "failed", "running": "has not finished"}
# A verdict that opens with one of these claims a pass.
PASS_VERDICT = re.compile(r"(?:pass(?:ed|es)?|ok|green|exit(?:ed)? 0)(?![\w-])", re.I)
# The word ahead of a script, dropped so `python3 x.py` and `x.py` are one command, and the flags that sit between.
RUNNER_WORD = re.compile(r"python[\d.]*|py|node|bash|sh|zsh")
RUNNER_FLAGS = ("-u", "-B", "-I", "-E")
# A segment that opens with one of these, or compiles a file, names a script and does not run it.
NOT_RUNS = frozenset(("cat", "head", "tail", "grep", "rg", "ls", "wc", "less", "sed", "diff", "stat", "file", "find",
                      "git", "echo", "printf"))
COMPILERS = frozenset(("py_compile", "compileall"))
CAPTURE = re.compile(r"^\s*(?:\w+=\$)?\(+")  # the `out=$(` or `(` ahead of a segment's command word
# An error result that opens so means the call never ran.
NOT_RUN = re.compile(r"\s*(?:<tool_use_error>|PreToolUse:\w+ hook error|Permission to use |Permission for this action was denied|"
                     r"The user doesn't want to proceed|This session is isolated in the worktree)")
# The opening of a harness line that names a background job. It counts only with a background marker in it.
BACKGROUND_STARTED = re.compile(r"Command .*?ID: ([\w-]+)")
# The lines the harness may add after its background text.
CWD_NOTE = re.compile(r"(?:\n(?:Session cwd remains|Shell cwd was reset to) [^\n]*)+$")
_NOTICE = re.compile(r"<task-notification>.*?</task-notification>", re.S)


def check_key(segment):
    """(assignments, argv) of the check one segment runs, or None: less wrappers, redirects and the runner word."""
    tokens = segment_tokens(strip_redirections(segment)) or []
    assignments = []
    while True:
        index = resolve_command(tokens) if tokens else None
        if index is None:
            return None
        assignments += [token for token in tokens[:index] if ASSIGNMENT.match(token)]
        tokens = list(tokens[index:])
        if basename(tokens[0]) not in ("verdict", "compile-queue"):
            break
        tokens = tokens[1:]
        while tokens and tokens[0] in ("run", "--"):
            tokens = tokens[1:]
    if basename(tokens[0]) == "cd":
        return None
    if RUNNER_WORD.fullmatch(basename(tokens[0])) and len(tokens) > 1:
        tokens = tokens[1:]
        while len(tokens) > 1 and tokens[0] in RUNNER_FLAGS:
            tokens = tokens[1:]
    return frozenset(assignments), (tokens[0].removeprefix("./"), *tokens[1:])


def same_command(claimed, other):
    """True when the key `other` is the claimed command. A claimed bare name is that name at any path."""
    if other is None or claimed[0] != other[0] or claimed[1][1:] != other[1][1:]:
        return False
    first, second = claimed[1][0], other[1][0]
    return first == second or ("/" not in first and basename(second) == first)


def same_script(claimed, other):
    """`same_command`, or one of the two scripts by an absolute path. Only a pass is matched this loosely."""
    if same_command(claimed, other):
        return True
    if other is None or claimed[0] != other[0] or claimed[1][1:] != other[1][1:]:
        return False
    first, second = claimed[1][0], other[1][0]
    return (os.path.isabs(first) and first.endswith("/" + second)) \
        or (os.path.isabs(second) and second.endswith("/" + first))


def module_run(key):
    """(assignments, module, arguments less flags) of a key, read the same with `-m` or as the module's own command."""
    if key is None:
        return None
    argv = key[1][1:] if key[1][0] == "-m" else key[1]
    return (key[0], argv[0], tuple(token for token in argv[1:] if not token.startswith("-"))) if argv else None


def names_script(segments, key):
    """True when a segment names the claimed script outside a read (NOT_RUNS), however the call runs it: any arguments,
    and no assignment the claim lacks."""
    assignments, script = key[0], key[1][0]
    if script == "-m":
        return any(module_run(check_key(segment)) == module_run(key) for segment in segments)
    if script.startswith("-"):  # a flag names no script
        return False
    named = re.compile(r"[^\s\"'()=;]*%s(?![\w.-])" % re.escape(basename(script)))
    for segment in segments:
        text = strip_redirections(CAPTURE.sub("", segment))
        paths = [path.removeprefix("./") for path in named.findall(text)]
        if not any(path == script or path.endswith("/" + script) or script.endswith("/" + path)
                   or ("/" not in script and basename(path) == script) for path in paths):
            continue
        tokens = segment_tokens(text) or []
        index = resolve_command(tokens) if tokens else None
        if index is None or basename(tokens[index]) in NOT_RUNS or COMPILERS.intersection(tokens):
            continue
        if {token for token in tokens[:index] if ASSIGNMENT.match(token)} <= assignments \
                and all(assignment in " ".join(segments) for assignment in assignments):
            return True
    return False


def claimed_checks(message, check_red_run):
    """(command text, key) of each command that a pass-claiming `Verified:` line of `message` names."""
    found = []
    for line in message.splitlines():
        line = line.rstrip()
        if check_red_run.VERIFIED_NONE.match(line) or not check_red_run.VERIFIED.match(line):
            continue
        command, verdict = line.split(": ", 1)[1].split(" -> ", 1)
        if not PASS_VERDICT.match(verdict.lstrip(" `*")):
            continue
        ends = []
        for number, segment in enumerate(split_segments(command.strip().strip("`"), ends)):
            key = None if number and ends[number - 1] == "|" else check_key(segment)
            if key:
                found.append((" ".join(segment.split()), key))
    return found


def _block_text(content):
    if isinstance(content, list):
        return "\n".join(str(block.get("text", "")) for block in content if isinstance(block, dict))
    return content if isinstance(content, str) else ""


def _tag(name, text):
    found = re.search(r"<%s>\s*(.*?)\s*</%s>" % (name, name), text, re.S)
    return found.group(1) if found else ""


def started_job(text):
    """The background job id of a result that ends with the harness's background text, or None. The harness puts its text
    after what the command printed, so output that quotes the text further up names no job. Only a result with no
    `toolUseResult` is read this way."""
    import guard_merge  # loaded before any shell_hit runs: the one home of the harness's background markers
    opening = BACKGROUND_STARTED.match(CWD_NOTE.sub("", text.rstrip()).rsplit("\n", 1)[-1])
    markers = guard_merge.READY_BACKGROUND_MARKERS + ("backgrounded",)  # the harness's text for a call the user backgrounded
    return opening.group(1) if opening and any(marker in opening.group(0) for marker in markers) else None


def transcript_runs(records, agent):
    """(calls, results, ended) of the transcript records: {call id: command} in order, {call id: (text, is_error,
    background task id)}, and {task id: its end status}. The main session's read skips sidechain records."""
    calls, results, ended, outputs = {}, {}, {}, set()

    def end(task, status, code):
        if task and status in ("completed", "failed", "killed", "stopped"):
            ended[task] = "failed" if status == "failed" or code not in ("", "0") else status

    for record in records:
        if record.get("isSidechain") and not agent:
            continue
        kind = record.get("type")
        message = record.get("message") if isinstance(record.get("message"), dict) else {}
        content = message.get("content")
        said = ""
        if kind == "queue-operation":
            said = _block_text(record.get("content"))
        elif kind == "attachment" and isinstance(record.get("attachment"), dict):
            if record["attachment"].get("type") == "queued_command":
                said = _block_text(record["attachment"].get("prompt"))
        elif kind == "user":
            said = _block_text(content)
        if said.lstrip().startswith(shared_names.TASK_NOTIFICATION_TAG):
            for notice in _NOTICE.findall(said):
                code = re.search(r"exit code (\d+)", _tag("summary", notice))
                end(_tag("task-id", notice), _tag("status", notice), code.group(1) if code else "")
        for block in content if isinstance(content, list) else ():
            if not isinstance(block, dict):
                continue
            if block.get("type") == "tool_use":
                if block.get("name") in SHELL_TOOLS:
                    calls[block.get("id")] = str((block.get("input") or {}).get("command", ""))
                elif block.get("name") == "TaskOutput":
                    outputs.add(block.get("id"))
            elif block.get("type") == "tool_result":
                text, use = _block_text(block.get("content")), block.get("tool_use_id")
                if use in outputs:
                    end(_tag("task_id", text), _tag("status", text), _tag("exit_code", text))
                elif use in calls:
                    extra = record.get("toolUseResult")
                    if extra is None:
                        task = started_job(text)
                    else:  # the harness's own field: with no `backgroundTaskId` in it, the call finished
                        task = extra.get("backgroundTaskId") if isinstance(extra, dict) else None
                    results[use] = (text, bool(block.get("is_error")), task)
    return calls, results, ended


def run_state(command, key, result, ended):
    """What one shell call says of the check `key`: "pass", "refused", "failed", "running", "unknown", or None when it
    says nothing."""
    import guard_merge  # loaded before any shell_hit runs: the one reader of a git call
    command = strip_heredoc_bodies(command)
    segments = [segment for segment in split_segments(command) if segment.strip()]
    keys = [check_key(segment) for segment in segments]
    exact = any(same_command(key, other) for other in keys)
    if not any(same_script(key, other) for other in keys):
        # A successful call that names the script some other way clears an earlier failure.
        if result is None or result[1] or (result[2] and ended.get(result[2]) != "completed"):
            return None
        return "pass" if names_script(segments, key) else None
    # A failure is the check's own only when it is the call's one command: no chain and no pipe.
    pinned = sum(1 for segment in segments
                 if not all(ASSIGNMENT.match(t) for t in (segment_tokens(segment) or [""]))
                 and (segment_tokens(segment) or [""])[0] != "cd") == 1
    text, is_error, task = result if result else ("", False, None)
    if result is None or (is_error and NOT_RUN.match(text)):
        # A call that also commits was stopped for the commit, or is a commit still being judged: it says nothing.
        if any((guard_merge.git_call_of(segment) or ("",))[0] == "commit" for segment in segments):
            return None
        state = "running" if result is None else "refused"
    elif task:
        status = ended.get(task)
        state = {None: "running", "completed": "pass", "failed": "failed" if pinned else "unknown"}.get(status, "unknown")
    elif is_error:
        state = "failed" if pinned and text.startswith("Exit code") else "unknown"
    else:
        state = "pass"
    return state if exact or state == "pass" else None


def session_records(payload):
    """(records, is an agent's) of the transcript that judges this call: an agent's own one. None records when the payload
    names no transcript. Raises OSError or ValueError when it cannot be read."""
    path, agent = payload.get("transcript_path"), payload.get("agent_id")
    if not path:
        return None, False
    if agent:
        from guard_checkout import AGENT_ID
        if not isinstance(agent, str) or not AGENT_ID.match(agent):
            return None, True
        import own_session
        path = own_session.agent_transcript_path(path, agent)
    _lint_on_path()
    import _transcript
    return _transcript.read_transcript_tail_counted(path)[0], bool(agent)


def under_cwd(text, cwd):
    """`text` with each path under the folder `cwd` written in its relative form, wherever the path sits."""
    root = (cwd or "").rstrip("/")
    if not root:
        return text
    return re.sub(r"(?<![\w./-])%s/(?=[^\s\"';&|()<>])" % re.escape(root), "", text)


def verified_line_hit(call):
    """Refuse a `git commit` whose `Verified:` line claims a pass for a check whose latest run did not pass. See the rule
    index."""
    stripped = getattr(call, "stripped", None)
    if not stripped or "commit" not in stripped:
        return
    import guard_merge  # loaded before any shell_hit runs: the one reader of a commit's message
    messages = [message for message in guard_merge.commit_messages(stripped, call.raw, call.cwd or "")
                if "Verified:" in message]
    if not messages:
        return
    try:
        check_red_run = guard_merge._red_run_module()
    except ImportError:  # a copy of the hooks with no lint folder beside it
        return
    # The claim, this call and each earlier run are all read through under_cwd, so their keys compare alike.
    claims = [claim for message in messages for claim in claimed_checks(under_cwd(message, call.cwd), check_red_run)]
    # A check this very call runs ahead of its commit is run again before the commit: it is not judged.
    for segment in split_segments(stripped):
        if (guard_merge.git_call_of(segment) or ("",))[0] == "commit":
            break
        own = check_key(under_cwd(segment, call.cwd))
        claims = [claim for claim in claims if not same_script(claim[1], own)]
    if not claims:
        return
    try:
        records, agent = session_records(call.payload)
    except (OSError, ValueError) as exc:
        print("verified line check unknown: transcript unreadable (%s)" % exc.__class__.__name__, file=sys.stderr)
        return
    if records is None:
        return
    calls, results, ended = transcript_runs(records, agent)
    calls.pop(call.payload.get("tool_use_id"), None)  # the commit's own call
    for text, key in claims:
        latest = None
        name = key[1][1] if key[1][0] == "-m" and len(key[1]) > 1 else basename(key[1][0])
        for use, command in calls.items():
            if name in command:  # the cheap test ahead of the parse
                latest = run_state(under_cwd(command, call.cwd), key, results.get(use), ended) or latest
        if latest in VERIFIED_STATES:
            refuse(call.tool, "deny", "verdict-claim-needs-run",
                   VERIFIED_REMEDY % (text[:MATCH_MAX], VERIFIED_STATES[latest]) + VERIFIED_CITE, text[:MATCH_MAX])


def hit(call):
    if call.tool not in SHELL_TOOLS:
        verdict_hit(call)


def shell_hit(call):
    verdict_hit(call)
    verified_line_hit(call)
