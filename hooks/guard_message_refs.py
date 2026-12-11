"""The guard's message-ref family: a send names only commits, pull requests and PR comments that exist.

guard.py is the only entry point, and it runs `hit(call)` for every judged call and `shell_hit(call)` for every shell
call, in _FAMILY_MODULES order (decision guard-split-by-family). Other files reach these names through `guard`.

Rule index:

  message-ref-missing
      deny. A send (SendMessage, mcp__claude-code-remote__send_message, mcp__ccd_session_mgmt__send_message, or a Bash or
      PowerShell `mail send`) from the main session whose text names a commit sha, a pull request or a PR comment of this
      repo that does not exist. The text is read only through hooks/send_text.py `send_texts`. This repo is the owner/repo of
      the origin url that hooks/mail.py `repo_parts` reads from the checkout's .git/config. The reason names each missing
      ref. An agent's call (a payload with an agent_id) is not judged. An override lifts it.
      (decision send-message-refs-resolve)

Only a clear answer refuses: a commit git says is missing in a full clone, a pull request with no refs/pull/N/head in a
good `git ls-remote`, or a comment on which `gh api` exits non-zero with `HTTP 404` on stderr. Anything else leaves the ref
unchecked: the call is allowed, and main() prints one additionalContext line that names each unchecked ref (print_note).

Cost: a send with no sha, PR, owner/repo#N or github.com link starts no process. Each git or gh read is limited to 5 s,
and a send makes at most 40 s of them: cat-file, rev-parse, ls-remote and five gh reads.
"""
import json
import os
import re
import subprocess

import _nowindow
from guard_core import refuse
from send_text import send_texts
from shared_names import BRANCH_PREFIXES

RULE = "message-ref-missing"
SHELL_TOOLS = ("Bash", "PowerShell")
REASON = (
    "Your message names refs this repo does not hold: %s. Check each with git or gh before you send it, and "
    "name only what exists. A commit that exists on origin may not be fetched into this checkout yet: run "
    "`git fetch origin`, then send it again. (decision send-message-refs-resolve)"
)
READ_LIMIT = 5   # seconds, for each git (cat-file, rev-parse, ls-remote) and gh read
REF_MAX = 20     # pull requests, and shas, judged in one send; the rest are named unchecked
GH_READS = 5     # comment links read with gh in one send; the rest are named unchecked

PENDING_NOTE = []  # the unchecked refs of this call, set while judging and printed by print_note() on an allow
_JUDGED = []       # the payload this process judged last, so a call that reaches shell_hit more than once is read once

# ---- the sha token: 7 to 12, or exactly 40, lowercase hex characters with a digit and a letter a-f, that touches no mark
SHA_HEX_RUN = re.compile(r"(?<![0-9A-Za-z])[0-9a-f]+(?![0-9A-Za-z])")
SHA_RANGE_BEFORE = re.compile(r"[0-9A-Za-z_/~^]\.{2,3}$")
SHA_RANGE_AFTER = re.compile(r"\.{2,3}[0-9A-Za-z_/~^]")
SHA_INDEX_HEADER = re.compile(r"index [0-9a-f]+\.\.[0-9a-f]+")
# The lookbehind lets a scheme start only at the start of its word, so a long run of letters with no `://` is tried once,
# not once per letter: without it the match is quadratic in the run's length.
URL_WORD = re.compile(r"(?<![\w+.-])[A-Za-z][\w+.-]*://\S*")
SHA_MARKS_END = re.compile(r"[.,;:)\]*\"`]*(?:\s|$)")
SHA_TOUCH = "-_/#@="
# A hex id right after one of these words is a mail or session id, never a commit: the 12-hex mail id and the 8-hex session id
# read as shas. The skip is per id, so a commit word and a hex run later on the same line is still judged.
SHA_ID_WORD = re.compile(r"(?<![\w-])(?:mail|session|id|re|reply\s+to)[\s#:`]*$", re.IGNORECASE)
QUOTED_SPAN = re.compile(r'"[^"\n]*"')
QUOTE_LINE = re.compile(r"\s*>(\s|$)")

# ---- the pull request forms
# A PR word, then the marks a writer puts between it and the number (`:`, `(`, `**`, a backtick, `number`), then the number.
PR_NUMBER = re.compile(r"\b(PRs?|pull\s+requests?)\b[\s:*`(]*(?:number\s+)?(#?)(\d+)(?!\w)", re.IGNORECASE)
# The word stands alone: `pr` inside a name (`msg-ref-pr-forms`, `hooks/pr.py`) is no PR word. `pull` counts only right
# before its number (`pull #N`) or in `pull request`, so the verb (`pull the list at #8`) is no PR word.
PR_WORD = re.compile(r"(?<![\w/.-])(PRs?|pull\s+requests?|pull(?=\s*#\d))(?![\w-]|\.\w)", re.IGNORECASE)
# The `#N` after other words or marks (`PR is #N`, `PR [#N]`, `pull #N`). The gap holds no digit, `#` or sentence end, so
# it never reaches a count (`PR: 2500 lines`) or a later sentence. A number ends at a non-word character, so a hex colour
# (`#0b0f14`) is no PR number; in the gap a number of exactly 6 or 8 digits is an all-digit colour. The gap is capped at 200
# characters, so a PR word with no `#N` near it costs a bounded scan, not one to the line end.
PR_GAP = re.compile(r"([^#\d.;!?]{0,200}?)#(?!(?:\d{6}|\d{8})(?!\d))(\d+)(?!\w)")
PR_GAP_WORDS = 6   # most words between the PR word and its `#N`; a longer gap is a different sentence
# A word that says the `#N` is an issue or another item, and a verb that closes one (`This PR closes #8`).
ISSUE_WORDS = r"issues?|tickets?|bugs?|items?|findings?|debts?"  # glossary-ok: the words a message uses for an issue, matched as text, not names this repo uses
CLOSING_WORDS = r"closes|closed|closing|fixes|fixed|fixing|resolves|resolved|resolving"
GAP_NOT = re.compile(r"\b(?:%s|%s)\b" % (ISSUE_WORDS, CLOSING_WORDS), re.IGNORECASE)
# The issue word or closing verb right before an `owner/repo#N`, so `Issue o/r#5` and `Fixes o/r#5` name no PR.
ISSUE_BEFORE = re.compile(r"\b(?:%s|%s)\W{0,3}$" % (ISSUE_WORDS, CLOSING_WORDS), re.IGNORECASE)
# The most characters an ISSUE_BEFORE match spans, so each ref's check searches a window of constant size.
ISSUE_BEFORE_SPAN = max(len(word.replace("?", "")) for word in (ISSUE_WORDS + "|" + CLOSING_WORDS).split("|")) + 3
OWN_REF = re.compile(r"(?<![\w./@:-])([\w.-]+)/([\w.-]+)#(\d+)")
PR_NUMBERED = re.compile(r"#(\d+)\s*\(\s*(?:PR|pull\s+request)\s*\)", re.IGNORECASE)
# A further number of a list: after `,`, `and`, `or`, `&` or `+`, with or without its own `#`; or after a space, with `#`.
PR_ITEMS = (
    re.compile(r"\s*,\s*(?:(?:and|or)\s+)?(#?)(\d+)(?!\w)", re.IGNORECASE),
    re.compile(r"\s+(?:and|or)\s+(#?)(\d+)(?!\w)", re.IGNORECASE),
    re.compile(r"\s*[&+]\s*(#?)(\d+)(?!\w)"),
    re.compile(r"\s+(#)(\d+)(?!\w)"),
)

# ---- which repo
GH_URL = re.compile(
    r"(?:https?://)?github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?/(pull|issues|commit)/([0-9A-Za-z]+)[^\s#]*"
    r"(?:#issuecomment-(\d+))?", re.IGNORECASE)
# The link text of a markdown link whose target is a github.com repo: group 1 is the text, 2 and 3 the owner and repo.
LINK_TEXT = re.compile(
    r"\[([^\]\n]*)\]\(\s*(?:https?://)?github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?/", re.IGNORECASE)
# An owner/repo and the mark right after it: `#` or `@`, `:`, or the word PR. The mark is empty for an owner/repo with
# none; a path of three or more parts is not one (`(?![\w/-])`).
REPO_MARKED = re.compile(r"(?<![\w./@:-])([\w.-]+)/([\w.-]+)(?![\w/-])(?=([#@:]|\s+(?i:PRs?)\b)?)")
LOWER_NAME = re.compile(r"[a-z0-9_.-]+")
FILE_END = re.compile(r"\.[A-Za-z0-9]{1,5}$")
# A remote name or one of this repo's branch prefixes, as the owner part of an owner/repo, is never another repo.
NOT_A_REPO = ("origin", "upstream") + tuple(prefix.rstrip("/") for prefix in BRANCH_PREFIXES)
# Slash pairs of plain English: with no mark they are no repo.
COMMON_PAIRS = frozenset(tuple(pair.split("/")) for pair in (
    "and/or either/or w/o n/a y/n pass/fail client/server test/lint bash/sh main/stable read/write input/output yes/no "
    "on/off true/false").split())
NO_REPO = ("", "")  # origin_of's answer for a cwd in no git repo: its PR and comment refs are not judged, and not named


def sha_token(token):
    return (re.fullmatch(r"[0-9a-f]+", token) is not None and (7 <= len(token) <= 12 or len(token) == 40)
            and re.search(r"[0-9]", token) is not None and re.search(r"[a-f]", token) is not None)


def sha_judged(line, run):
    """True when the hex run of `line` is judged: no touching mark, bar the range and sentence-mark forms."""
    before, after = line[:run.start()], line[run.end():]
    if before and before[-1] in SHA_TOUCH:
        return False
    if before.endswith(".") and not SHA_RANGE_BEFORE.search(before):
        return False
    if after and after[0] in SHA_TOUCH:
        return False
    if after.startswith(".") and not (SHA_RANGE_AFTER.match(after) or SHA_MARKS_END.match(after)):
        return False
    return True


def unquoted(line):
    """`line` with each double-quoted span that closes on it blanked to spaces, or None when it is a `> ` quote line:
    quoted text may come from another repo."""
    if QUOTE_LINE.match(line):
        return None
    return QUOTED_SPAN.sub(lambda m: " " * len(m.group()), line)


def line_shas(raw):
    """The sha tokens of one line, in order of first sight."""
    if SHA_INDEX_HEADER.match(raw):
        return []
    line = unquoted(raw)
    if line is None:
        return []
    line = URL_WORD.sub(lambda m: " " * len(m.group()), line)
    found = []
    for run in SHA_HEX_RUN.finditer(line):
        token = run.group()
        if (sha_token(token) and token not in found and sha_judged(line, run)
                and not SHA_ID_WORD.search(line[:run.start()])):
            found.append(token)
    return found


def origin_of(where):
    """(owner, repo) lowercased from the raw origin url of the checkout at `where` (hooks/mail.py repo_parts reads it from
    .git/config, so an insteadOf rewrite is not applied), NO_REPO when `where` is in no git repo, else None."""
    if not where or not os.path.isdir(where):
        return None
    try:
        import mail
        if mail.git_config(where) is None:
            return NO_REPO
        parts = mail.repo_parts(where)
    except Exception:
        return None
    return (parts[0].lower(), parts[1].lower()) if parts else None


def checkout_top(where):
    """The names at the top level of the checkout that holds `where`, found by walking up to its `.git`. Empty when no
    checkout or no listing can be read, so every token then reads as "not a path"."""
    here = os.path.abspath(where) if where else ""
    while here:
        if os.path.exists(os.path.join(here, ".git")):
            try:
                return frozenset(os.listdir(here))
            except OSError:
                return frozenset()
        parent = os.path.dirname(here)
        if parent == here:
            break
        here = parent
    return frozenset()


def names_other_repo(line, this, top=frozenset()):
    """True when `line` holds an owner/repo that is not `this`: a ref on that line is that repo's. The `#` and `@` marks
    count for any owner and name. With any other mark, or none, only a lowercase owner and name that are not all digits
    count, so `CI/CD:`, `Done/Next:` and `2/3:` are labels. Where no `#`, `@` or `:` mark and no `PR` word follows, the
    token is no repo when its first segment is a top-level name of the checkout (`top`, so `bin/merge` is a path) or the
    pair is in COMMON_PAIRS (`and/or`)."""
    bare = URL_WORD.sub(" ", GH_URL.sub(" ", line))
    for owner, repo, mark in REPO_MARKED.findall(bare):
        repo = repo.rstrip(".")  # a sentence's closing full stop
        if owner.lower() in NOT_A_REPO or FILE_END.search(repo):
            continue
        if mark not in ("#", "@") and not (LOWER_NAME.fullmatch(owner) and LOWER_NAME.fullmatch(repo)
                                           and not owner.isdigit() and not repo.isdigit()):
            continue
        if not mark and (owner in top or (owner, repo) in COMMON_PAIRS):
            continue
        if (owner.lower(), repo.lower()) != this:
            return True
    return False


def other_link_text_blanked(line, this):
    """`line` with the link text of each link to another repo's github.com page blanked, so `[PR #8](.../o/other/pull/8)`
    names no PR of this repo. A link to this repo keeps its text."""
    if this is None:
        return line

    def blank(found):
        if (found.group(2).lower(), found.group(3).lower()) == this:
            return found.group()
        return " " * (len(found.group(1)) + 2) + found.group()[len(found.group(1)) + 2:]

    return LINK_TEXT.sub(blank, line)


def pr_list(line, at, plural):
    """(the further numbers of a list that starts at `at`, where the list ends). After a singular word a further number
    needs its own `#`."""
    prs = []
    while True:
        for item in PR_ITEMS:
            more = item.match(line, at)
            if more and (plural or more.group(1) == "#"):
                break
        else:
            return prs, at
        prs.append(more.group(2))
        at = more.end()


def line_prs(line):
    """The PR numbers a line names in words: `PR #N`, `PR: #N`, `PR number N`, `PRs 7 and 8`, `pull request #N`, `#N (PR)`,
    and a `#N` after other words or marks (`PR is #N`, `PR [#N]`, `pull #N`). After a singular word a further number in a
    list needs its own `#`, so `PR #7, 12 files` names one PR. After `:` or `(` the number needs its `#`."""
    prs = []
    for word in PR_WORD.finditer(line):
        plural = word.group(1).lower().endswith("s")
        at = word.end()
        found = PR_NUMBER.match(line, word.start())
        if found:
            if not found.group(2) and re.search(r"[:(]", line[found.end(1):found.start(3)]):
                continue
            prs.append(found.group(3))
            more, at = pr_list(line, found.end(), plural)
            prs += more
        # Each `#N` after the word is judged by the same gap rule, so `PR #7 is #8` names both.
        while True:
            gap = PR_GAP.match(line, at)
            # A PR word inside the gap starts its own pass, so the numbers after it are not claimed again here.
            if not gap or GAP_NOT.search(gap.group(1)) or PR_WORD.search(gap.group(1)) \
                    or len(re.findall(r"[A-Za-z']+", gap.group(1))) > PR_GAP_WORDS:
                break
            prs.append(gap.group(2))
            more, at = pr_list(line, gap.end(), plural)
            prs += more
    prs += PR_NUMBERED.findall(line)
    return prs


def refs_of(text, where):
    """(shas, prs, comments, origin, unchecked) a text names for this repo. A process starts only when a PR, a link, or a sha
    on a line that holds an owner/repo with a mark needs the origin; a text with no ref starts none."""
    origin = []

    def this():
        if not origin:
            origin.append(origin_of(where))
        return origin[0]

    tops = []

    def top():
        if not tops:
            tops.append(checkout_top(where))
        return tops[0]

    shas, prs, comments, prs_seen, kept = [], [], [], set(), []
    for raw in text.split("\n"):
        line = unquoted(raw)
        if line is None:
            continue
        kept.append(line)
        if LINK_TEXT.search(line) and this() is not None:
            line = other_link_text_blanked(line, this())
            raw = other_link_text_blanked(raw, this())
        # line_shas takes the raw line and applies the quote rule itself: a second pass would read the spaces left by a
        # blanked leading `"..."` as the indent of a `> ` quote line, and skip the rest of the line.
        found = line_shas(raw)
        numbers = line_prs(line)
        if "#" in line and OWN_REF.search(line) and this() is not None:
            numbers += [ref.group(3) for ref in OWN_REF.finditer(line)
                        if (ref.group(1).lower(), ref.group(2).lower()) == this()
                        and not ISSUE_BEFORE.search(line, max(0, ref.start() - ISSUE_BEFORE_SPAN), ref.start())]
        if (found or numbers) and REPO_MARKED.search(line) and this() is not None and names_other_repo(line, this(), top()):
            continue
        for sha in found:
            if sha not in shas:
                shas.append(sha)
        for number in numbers:
            if number not in prs_seen:  # a set, so a line of many distinct numbers dedupes in linear time
                prs_seen.add(number)
                prs.append(number)
    joined = "\n".join(kept)
    if re.search(r"github\.com", joined, re.IGNORECASE):
        for owner, repo, kind, ident, comment in GH_URL.findall(joined):
            # With no origin no link can be matched to this repo, so a pull or comment link is named unchecked below.
            if this() is not None and (owner.lower(), repo.lower()) != this():
                continue
            if kind.lower() == "pull" and ident.isdigit() and ident not in prs:
                prs.append(ident)
            if kind.lower() == "commit" and this() is not None and sha_token(ident.lower()) and ident.lower() not in shas:
                shas.append(ident.lower())
            if comment and comment not in comments:
                comments.append(comment)
    unchecked = []
    if (prs or comments) and this() == NO_REPO:
        prs, comments = [], []
    elif (prs or comments) and this() is None:
        unchecked = ["PR #" + n for n in prs] + ["comment " + c for c in comments]
        prs, comments = [], []
    unchecked += list(shas[REF_MAX:]) + ["PR #" + n for n in prs[REF_MAX:]] + ["comment " + c for c in comments[GH_READS:]]
    return shas[:REF_MAX], prs[:REF_MAX], comments[:GH_READS], (origin[0] if origin else None), unchecked


def run_read(program, where, *args, **kwargs):
    """One git or gh read with the READ_LIMIT: the finished process, or None when it cannot run."""
    try:
        return _nowindow.run([_nowindow.resolve_program(program), *args], cwd=where, capture_output=True, encoding="utf-8",
                             errors="replace", timeout=READ_LIMIT, stdin=kwargs.pop("stdin", subprocess.DEVNULL), **kwargs)
    except Exception:
        return None


def shas_state(where, shas):
    """(missing, unchecked) for `shas` in the repo at `where`: the shas that are no commit, and the shas git gave no clear
    answer for (git fails, `where` is no repo, or a miss in a shallow clone). One `git cat-file --batch-check` call, and
    one `rev-parse` more on a miss."""
    if not shas:
        return [], []
    if not where or not os.path.isdir(where):
        return [], list(shas)
    done = run_read("git", where, "cat-file", "--batch-check", stdin=None, input="".join(sha + "^{commit}\n" for sha in shas))
    if done is None:
        return [], list(shas)
    answers = done.stdout.splitlines()
    if done.returncode != 0 or len(answers) != len(shas):
        return [], list(shas)
    missing = [sha for sha, answer in zip(shas, answers) if answer.rstrip().endswith(" missing")]
    if not missing:
        return [], []
    shallow = run_read("git", where, "rev-parse", "--is-shallow-repository")
    if shallow is None or shallow.returncode != 0 or shallow.stdout.strip() == "true":
        return [], missing
    return missing, []


def prs_state(where, prs):
    """(missing PR numbers, unchecked PR numbers): one `git ls-remote origin` for all of them."""
    done = run_read("git", where, "ls-remote", "origin", *["refs/pull/%s/head" % n for n in prs],
                    env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
    if done is None or done.returncode != 0:
        return [], prs
    held = set(re.findall(r"refs/pull/(\d+)/head", done.stdout))
    return [n for n in prs if n not in held], []


def comment_state(where, origin, comment):
    """'found', 'missing' (gh exits non-zero with `HTTP 404` on stderr) or 'unchecked' for one comment link."""
    done = run_read("gh", where, "api", "repos/%s/%s/issues/comments/%s" % (origin[0], origin[1], comment))
    if done is None:
        return "unchecked"
    if done.returncode == 0:
        return "found"
    return "missing" if "HTTP 404" in (done.stderr or "") else "unchecked"


def check_text(text, where):
    """(missing, unchecked): the refs of one text that do not exist, and the refs no clear answer was read for."""
    shas, prs, comments, origin, unchecked = refs_of(text, where)
    missing, unknown = shas_state(where, shas)
    missing, unchecked = list(missing), unchecked + unknown
    if prs:
        gone, unknown = prs_state(where, prs)
        missing += ["PR #" + n for n in gone]
        unchecked += ["PR #" + n for n in unknown]
    for comment in comments:
        state = comment_state(where, origin, comment)
        if state == "missing":
            missing.append("comment " + comment)
        elif state == "unchecked":
            unchecked.append("comment " + comment)
    return missing, unchecked


def judge_send(call):
    """Refuse a main-session send that names a missing ref. See the rule index."""
    if not isinstance(call.payload, dict) or call.payload.get("agent_id") or not call.cwd:
        return
    if _JUDGED and _JUDGED[0] is call.payload:
        return
    _JUDGED[:] = [call.payload]
    missing, unchecked = [], []
    for text in send_texts(call.payload):
        gone, unknown = check_text(text, call.cwd)
        missing += [ref for ref in gone if ref not in missing]
        unchecked += [ref for ref in unknown if ref not in unchecked]
    if missing:
        refuse(call.tool, "deny", "message-ref-missing", REASON % ", ".join(missing), ", ".join(missing))
    PENDING_NOTE.extend(unchecked)


def print_note():
    """The additionalContext that names each ref no answer was read for, printed by main() once the call is allowed. It has
    no permissionDecision, since an explicit allow would skip the permission prompt the main session shows, and it carries
    no git or gh error text."""
    if PENDING_NOTE:
        names = ", ".join(dict.fromkeys(PENDING_NOTE))
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": (
            RULE + ": could not check " + names + " (no clear answer from git, the remote or gh, or over the limit of a "
            "send); the message was sent unchecked.")}}))


def hit(call):
    if call.tool not in SHELL_TOOLS:
        judge_send(call)


def shell_hit(call):
    judge_send(call)


# INSTALL_ID = "uninstalled"
