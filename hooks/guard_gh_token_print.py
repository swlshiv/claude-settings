"""The guard's gh-token-print family: a session shell call that prints the gh token or the environment.

guard.py loads this module in _FAMILY_MODULES order and calls `shell_hit` for each Bash and PowerShell call.

Rule index:

  gh-token-print
      deny. A call that shows GH_TOKEN, which the session login hook (hooks/session_gh_login.py) sets in every Bash call:
      a print verb (`echo`, `printf`, `cat`, `tee`, PowerShell `Write-Output`, `Out-File` ...) or a here-string that takes
      the variable, the variable as a command or as a whole PowerShell statement, `gh auth token` that is not the value
      of an assignment, `gh auth status -t`, a listing of the environment (`env`, `printenv`, `set`, `export`,
      `export -p`, `declare -x`, `Get-ChildItem Env:`), and a trace (`set -x`, `bash -x`) in a call that names the token.
      Passes: a test that shows nothing (`[ -n "$GH_TOKEN" ]`, `${GH_TOKEN:+set}`, `if ($env:GH_TOKEN) {...}`), the token
      handed to a command (`env -u GH_TOKEN gh ...`, `GH_TOKEN=$(gh auth token -u <login>) gh ...`), `printenv` of another
      variable, a pipe of the variable into `gh`, `docker` or `git`, and text or a comment that only names the variable.
      An owner override lifts it.

Mistake: the hook puts the token in every Bash call's environment, so a session that prints it, or lists the environment,
writes the token into its transcript. Harm: a live token of the owner's account sits in a log (debt
gh-login-shared-by-sessions, the reviewer's finding F1). This rule narrows that; it does not remove it.

KNOWN LIMITS (pass): a token copied to another variable and printed (`X=$GH_TOKEN; echo $X`), a script or interpreter that
prints it (`python -c`, `node -e`, `[Console]::WriteLine`), `cat /proc/self/environ`, `curl -v` with the token in a header, a
file the token was written into and then read, and a Bash call whose own GH_TOKEN is another value.
"""
# INSTALL_ID = "uninstalled"
import re

import guard_core
from guard_core import (_split_heredocs, basename, command_indexes, gh_auth_shows_token, is_powershell, prints_environment,
                        segment_tokens, split_segments, strip_heredoc_bodies, walk_quotes)
from guard_env import substitution_commands

GH_TOKEN_REASON = (
    "Rule (gh-token-print): the session login hook puts the gh token in GH_TOKEN for every Bash call, so a command that "
    "prints the token, or lists the environment, writes the token into the transcript, where it stays. This call %s. "
    "Remedy: test the variable without showing it: `[ -n \"$GH_TOKEN\" ]` or `echo ${GH_TOKEN:+set}` in Bash, "
    "`if ($env:GH_TOKEN) { 'set' }` in PowerShell. Hand the token to the command that needs it (`gh ...`, or "
    "`GH_TOKEN=$(gh auth token -u <login>) gh ...`) and drop the print. `gh auth token` is allowed only as the value of an "
    "assignment. To see which login a call uses, run `gh api user --jq .login`. "
    "(decision env-file-stays-unread, a secret's value stays out of the session; the debt gh-login-shared-by-sessions says why the token is there)"
)

# The variable's value, as a Bash or PowerShell expansion. `${GH_TOKEN:+set}`, `${GH_TOKEN+set}` and `${#GH_TOKEN}` hold no value.
TOKEN_VALUE = re.compile(r"\$GH_TOKEN(?!\w)|\$\{GH_TOKEN(?!\w)(?!:?\+)|\$\{?env:GH_TOKEN(?!\w)", re.I)
TOKEN_WORD = re.compile(r"GH_TOKEN", re.I)
AUTH_TOKEN = re.compile(r"(?<![\w.-])gh(?:\.exe)?\s+auth\s+token(?![\w-])", re.I)
# A call that cannot name a token or an environment listing never reaches the reader.
QUICK = re.compile(r"GH_TOKEN|(?<![\w.-])gh(?:\.exe)?\s+auth|(?<![\w-])(?:env|printenv|set|export|declare|typeset)(?![\w-])|env:",
                   re.I)
PRINTENV_NAMES = ("GH_TOKEN",)

BASH_PRINTERS = {"echo", "printf", "print", "cat", "tee", "head", "tail", "less", "more", "od", "xxd", "base64", "rev"}
PS_PRINTERS = {"write-output", "write-host", "echo", "write", "out-file", "out-host", "out-string", "out-default", "set-content",
               "add-content", "tee-object", "write-error", "write-warning", "write-verbose", "write-debug",
               "write-information", "format-list", "format-table", "fl", "ft"}
# A pipe that ends in one of these takes the token as input and prints none of it (`wc` and the hashers print a count or a digest).
CONSUMERS = {"gh", "gh.exe", "docker", "podman", "git", "clip", "clip.exe", "pbcopy", "wc", "sha256sum", "md5sum", "shasum",
             "cksum"}
# A stage in the middle of a pipe that copies its input to a file or to the screen before the consumer reads it.
PIPE_LEAKS = {"tee", "tee-object"}
TRACE_SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}

# The text before `gh auth token`, read right to left. _strip_wrap drops the words that run a command (`env -u NAME`, `sudo`);
# COMMAND_AT says the next word is a command; the ASSIGNMENT forms say the token is the value of `NAME=$(`, `NAME="$(`, a
# backtick, or PowerShell `$env:NAME = (` / `$(`.
WRAP_WORD = re.compile(r"(?<![\w-])(?:env|sudo|exec|command|time|nohup|builtin)$")
WRAP_WORD_BARE = re.compile(r"(?:env|sudo|exec|command|time|nohup|builtin)$")
WRAP_FLAG = re.compile(r"-(?!u$)[A-Za-z]\w*$")
WRAP_ASSIGN = re.compile(r"[A-Za-z_]\w*=\S*$")
COMMAND_AT = re.compile(r"(?:^|[;&|(){`\n!]|\$\(|(?<![\w-])(?:then|do|else|elif))\s*$")
ASSIGN_BASH = re.compile(r"(?<![\w$])[A-Za-z_]\w*=\"?(?:\$\(|`)\s*$")
ASSIGN_PS = re.compile(r"\$(?:env:)?\{?\w+\}?\s*=\s*\$?\(\s*$", re.I)


def _strip_wrap(text):
    """`text` without its trailing run of command-running words and their options (`env -u NAME A=1`, `sudo -n`), or
    `text` itself when it ends with no such run. The run starts at a wrapper word (the first word may follow other
    characters, as in `$(env`), then holds wrapper words, flags, assignments and `-u NAME` pairs. One right-to-left
    pass over the words, with no regex that repeats a group, so a long run of `env -u env ` cannot make it backtrack."""
    if not text[-1:].isspace():
        return text
    words = [(found.start(), found.group()) for found in re.finditer(r"\S+", text)]
    count = len(words)
    # good[i]: words i.. are all words, flags, assignments and `-u NAME` pairs, so a run may continue through them.
    good = [False] * (count + 1)
    good[count] = True
    for index in range(count - 1, -1, -1):
        word = words[index][1]
        if word == "-u":
            good[index] = index + 1 < count and bool(re.fullmatch(r"\w+", words[index + 1][1])) and good[index + 2]
        elif WRAP_FLAG.match(word) or WRAP_ASSIGN.match(word) or WRAP_WORD_BARE.match(word):
            good[index] = good[index + 1]
    for index in range(count):
        found = WRAP_WORD.search(words[index][1])
        if found and good[index + 1]:
            return text[:words[index][0] + found.start()]
    return text


def _quote_states(text):
    """The quote state at each index of `text`: "" outside quotes, else the open quote char."""
    return {index: quote for index, _char, quote in walk_quotes(text)}


def _auth_token_hit(segment):
    """What a `gh auth token` of one segment prints, or "". It is read where it runs as a command: at the start of a
    segment, after `;`, `|`, `(`, `$(` or a backtick. It passes as the value of an assignment, and in text that is quoted or an
    argument of another command."""
    states = None
    for found in AUTH_TOKEN.finditer(segment):
        before = _strip_wrap(segment[:found.start()])
        if not COMMAND_AT.search(before):
            continue
        states = states or _quote_states(segment)
        quote = states.get(found.start(), "")
        if quote == "'" or (quote == '"' and not re.search(r"(?:\$\(|`)\s*$", before)):
            continue
        assigned = ASSIGN_BASH.search(before) or ASSIGN_PS.search(before)
        if assigned and not states.get(assigned.start(), ""):
            continue
        return "prints the token with `gh auth token` outside an assignment"
    return ""


def _status_hit(words):
    """The reason when one segment runs `gh auth status` with a flag that shows the token, else ""."""
    for i in command_indexes(words):
        if basename(words[i]) in ("gh", "gh.exe") and list(words[i + 1:i + 2]) == ["auth"]:
            args = list(words[i + 2:])
            sub = next((a for a in args if not a.startswith("-")), "")
            if sub == "status" and gh_auth_shows_token(args):
                return "prints the token with `gh auth status -t`"
    return ""


def _words(segment, tokens):
    """The words of one segment: its tokens, or its blank-split text when the reader cannot parse it."""
    return list(tokens) if tokens is not None else segment.split()


def _first_command(words):
    index = list(command_indexes(words))[:1]
    return basename(words[index[0]]).lower() if index else ""


def _expands_token(segment):
    """True when `segment` holds the variable outside single quotes, the only place bash leaves `$GH_TOKEN` as text."""
    states = None
    for found in TOKEN_VALUE.finditer(segment):
        states = states or _quote_states(segment)
        if states.get(found.start(), "") not in ("'", "$'"):
            return True
    return False


def _print_hit(words, powershell, piped_to, segment):
    """The reason when one segment shows the token's value, else "". `piped_to` is the command word that ends the pipe this
    segment feeds, or "" when its output is not piped or a stage of the pipe copies it out (`tee`)."""
    holders = [i for i, word in enumerate(words) if TOKEN_VALUE.search(word)]
    if not holders or not _expands_token(segment):
        return ""
    if "<<<" in words and any(i > words.index("<<<") for i in holders):
        return "feeds the token to a command through a here-string"
    if powershell:
        # A statement that starts with the variable is written to the output, unless it assigns or its pipe feeds a non-printer.
        lead = "$" + words[0].lstrip("($\"'").rstrip(")\"'")
        bare = TOKEN_VALUE.match(lead)
        if bare and lead[bare.end():] in ("", "}") and (len(words) == 1 or words[1] not in ("=", "+=")):
            if piped_to and piped_to not in PS_PRINTERS:
                return ""
            return "writes the token to the output as a bare PowerShell statement"
    elif any(TOKEN_VALUE.search(words[i]) for i in command_indexes(words)):
        return "runs the token as a command, and the shell prints it in its error"
    printers = PS_PRINTERS if powershell else BASH_PRINTERS
    for i in command_indexes(words):
        if basename(words[i]).lower() in printers and any(j > i for j in holders):
            if piped_to in CONSUMERS:
                return ""
            return "prints the token with %s" % basename(words[i])
    return ""


def _trace_hit(words, uses_token):
    """The reason when one segment turns tracing on (`bash -x`, `set -x`) in a call that names the token, else ""."""
    if not uses_token:
        return ""
    for i in command_indexes(words):
        if basename(words[i]) not in TRACE_SHELLS:
            continue
        for arg in words[i + 1:]:
            if not arg.startswith("-"):
                break
            if not arg.startswith("--") and "x" in arg[1:]:
                return "traces the commands of %s -x, which prints the token" % basename(words[i])
    return ""


def _text_hit(text, uses_token, check_auth):
    """The reason when one script (a command, or the text of a substitution in it) shows the token, else ""."""
    ends = []
    segments = split_segments(text, ends)
    readings = [(segment, segment_tokens(segment), ends[i] if i < len(ends) else "") for i, segment in enumerate(segments)]
    powershell = is_powershell(text)
    for i, (segment, tokens, end) in enumerate(readings):
        words = _words(segment, tokens)
        if check_auth:
            hit = _auth_token_hit(segment)
            if hit:
                return hit
        hit = _status_hit(words)
        if hit:
            return hit
        piped_to = ""
        if end == "|":   # the last command of the pipe this segment feeds
            j = i + 1
            while j + 1 < len(readings) and readings[j][2] == "|":
                j += 1
            if j < len(readings):
                piped_to = _first_command(_words(readings[j][0], readings[j][1]))
            if any(_first_command(_words(readings[k][0], readings[k][1])) in PIPE_LEAKS for k in range(i + 1, min(j, len(readings)))):
                piped_to = ""
        hit = _print_hit(words, powershell, piped_to, segment)
        if hit:
            return hit
        printed = prints_environment(words, PRINTENV_NAMES)
        if printed and (printed != "set -x" or uses_token):
            return "lists the environment with %s" % printed
        hit = _trace_hit(words, uses_token)
        if hit:
            return hit
    return ""


def shell_hit(call):
    """Refuse (rule gh-token-print) a Bash or PowerShell call that shows the gh token or lists the environment. A call with
    no word that could name either passes unread."""
    raw = getattr(call, "raw", None) or ""
    if not raw or not QUICK.search(raw):
        return
    uses_token = bool(TOKEN_WORD.search(raw) or AUTH_TOKEN.search(raw))
    if "<<" in raw:
        # An unquoted delimiter makes bash expand the body before the command reads it, so the token lands in the text.
        for quote, body, _header in _split_heredocs(raw)[1]:
            if not quote and TOKEN_VALUE.search(body):
                guard_core.refuse(call.tool, "deny", "gh-token-print",
                                  GH_TOKEN_REASON % "expands the token into the body of a heredoc with an unquoted delimiter",
                                  " ".join(raw.split())[:80])
    # A heredoc body is text a command holds, so it is read as shell only when a shell runs it; a substitution in an unquoted
    # body stays in view as a line.
    stripped = strip_heredoc_bodies(raw, shells_only=True, per_body=True)
    # The substitutions are read for prints; `gh auth token` inside one is the assignment's value, judged on the whole text.
    texts = [(stripped, True)] + [(inner, False) for inner in substitution_commands(raw, stripped, arithmetic=False)]
    for text, check_auth in texts:
        hit = _text_hit(text, uses_token, check_auth)
        if hit:
            guard_core.refuse(call.tool, "deny", "gh-token-print", GH_TOKEN_REASON % hit, " ".join(text.split())[:80])
