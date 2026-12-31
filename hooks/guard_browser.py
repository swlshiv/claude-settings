"""The guard's browser-keychain rule: a Chromium launched by a script or a command with no mock keychain.
`browser_run_hit` also answers "does this command start a browser" for the compile queue (decision `machine-load-brake`).

guard.py is the only entry point. Decision `render-browser-no-keychain` holds the incident and the ruling.

A Playwright or Puppeteer Chromium on macOS asks for the owner's login keychain ("Chromium Safe Storage").
Two switches keep it away: `--use-mock-keychain` and `--password-store=basic`. This file finds a launch
that carries neither or only one, in a shell command or in the text a Write or Edit would leave in a script.
A script that spawns a Chrome or Chromium binary itself (`spawn`, `execFile`, Python's `subprocess`) also needs
`--headless`: a copied launcher without it opens a headed Chrome for Testing window.
"""
import collections
import itertools
import os
import re

from guard_core import (
    _split_heredocs, basename, inline_script, resolve_command, segment_tokens, split_segments,
)
from guard_kill import _PW_RUNNERS, _pw_name   # the one home of "this token names the Playwright CLI"

# The two switches. bin/shoot and skills/waiting-page/check_designs.mjs each spell them as a literal.
BROWSER_FLAGS = ("--use-mock-keychain", "--password-store=basic")

BROWSER_KEYCHAIN_REASON = (
    "Rule (browser-keychain): this launches a Chromium without both `--use-mock-keychain` and "
    "`--password-store=basic`. On macOS a test browser then asks for the owner's keychain password "
    "(\"Chromium Safe Storage\"), and a click on Allow hands it the owner's stored secrets. "
    "Remedy: render with the built-in browser pane, or run `shoot --file <html file> --out <folder>` or `shoot --url <url> --out <folder>` "
    "(the shared tool). A script that must launch a Chromium passes "
    "`args: [\"--use-mock-keychain\", \"--password-store=basic\"]` (Python: `args=[...]`). "
    "A script that spawns a Chrome binary passes `--headless=new` as well. "
    "(decision render-browser-no-keychain)"
)

_JS_EXT = {".js", ".mjs", ".cjs", ".jsx", ".ts", ".mts", ".cts", ".tsx"}
_PY_EXT = {".py"}
_SH_EXT = {".sh", ".bash", ".zsh"}
# A file with none (a bin/ tool) is a script when its first line is a shebang; the write reads it to know.
BROWSER_SCRIPT_EXTENSIONS = _JS_EXT | _PY_EXT | _SH_EXT | {""}
_INTERPRETERS = {
    "node": "js", "nodejs": "js", "bun": "js", "deno": "js", "tsx": "js", "ts-node": "js",
}
_PYTHON = re.compile(r"python[\d.]*$")
# A package runner carries the real program after its own words and flags: `npx -p playwright node -e`, `pnpm exec tsx -e`,
# `uv run python -c`, `python3 -m playwright open`. These are the runners beside the Playwright ones in guard_kill.
_RUNNERS = set(_PW_RUNNERS) | {"uv", "uvx", "pipx"}
_SHELLS = {"sh", "bash", "zsh", "dash", "ksh"}

# The launch call of the two libraries. Python's `launch_persistent_context` is the same call.
_LAUNCH = re.compile(r"\b(?:chromium|puppeteer)\s*\.\s*(?:launch|launchPersistentContext|launch_persistent_context)\s*\(")
# `require('puppeteer').launch(`: the module name is a string, so it is read in the plain text, and counts only
# where the same spot is live code in the masked text.
_REQUIRE_LAUNCH = re.compile(
    r"\brequire\s*\(\s*['\"](?:puppeteer|puppeteer-core)['\"]\s*\)\s*\.\s*launch\s*\(")
# A literal `args` list. A call with none and an argument (`launch(opts)`, `launch({ ...base })`) takes its switches from a
# constant beside it, so both switches in the text pass it.
_LITERAL_ARGS = re.compile(r"\bargs\b\s*[:=]\s*\[")
_SPREAD = re.compile(r"\.\.\.|(?:^|,)\s*\*")
# The Playwright CLI commands that open Chromium by default. The CLI takes no Chromium switches.
_PW_CHROMIUM_COMMANDS = {"screenshot", "pdf", "open", "codegen", "cr", "chromium"}
_PW_OTHER_BROWSERS = {"firefox", "ff", "webkit", "wk"}
# A Chromium binary run by hand: Chrome for Testing, Playwright's cache build, a system Chromium or Chrome.
_BINARY = re.compile(
    r"(?:google[ -]chrome(?:[ -]for[ -]testing|[ -]stable)?|chromium(?:-browser)?|chrome|chrome-headless-shell|headless_shell)$")
# A script that starts a Chrome binary itself. Python's `subprocess` calls and `Popen` take the program as the first
# element of an argv list; the JS calls take it as the first argument.
_JS_SPAWN = re.compile(r"\b(?:spawn|spawnSync|execFile|execFileSync)\s*\(")
_PY_SPAWN = re.compile(
    r"\b(?:subprocess\s*\.\s*(?:Popen|run|call|check_call|check_output)|Popen|create_subprocess_exec)\s*\(")
_CHROME_NAME = re.compile(r"chrom(?:e|ium)|headless[_-]shell", re.I)
_SPAWN_FLAGS = ("--headless",) + BROWSER_FLAGS
_OPENS_NO_BROWSER = re.compile(r"""['"](?:--version|--help|-v|-h)['"]""")
_ARGV_LIST = re.compile(r"\s*(?:args\s*=\s*)?\[")
_DEPTH = 3


def _blank(buf, start, end):
    for at in range(start, end):
        if buf[at] != "\n":
            buf[at] = " "


def _mask(text: str, lang: str):
    """Return (masked, plain), both as long as `text`. Both blank each comment. `masked` also blanks the inside of
    each string, so a call named in a string or a comment is no call. `plain` keeps the strings, which is where
    the switches are read. `js` has `//`, `/* */` and backtick strings. `py` has `#` and triple quotes. A
    quoted string ends at its line end (a lone apostrophe in JSX text then spoils one line, never the rest)."""
    size = len(text)
    masked, plain = list(text), list(text)
    at = 0
    while at < size:
        char, two = text[at], text[at:at + 2]
        if (lang == "js" and two == "//") or (lang == "py" and char == "#"):
            end = text.find("\n", at)
            end = size if end < 0 else end
            _blank(masked, at, end)
            _blank(plain, at, end)
            at = end
        elif lang == "js" and two == "/*":
            end = text.find("*/", at + 2)
            end = size if end < 0 else end + 2
            _blank(masked, at, end)
            _blank(plain, at, end)
            at = end
        elif lang == "py" and text[at:at + 3] in ('"""', "'''"):
            close = text.find(text[at:at + 3], at + 3)
            end = size if close < 0 else close + 3
            _blank(masked, at + 3, max(at + 3, end - 3))
            at = end
        elif char in "'\"`":
            end = at + 1
            while end < size:
                if text[end] == "\\":
                    end += 2
                    continue
                if text[end] == char or (text[end] == "\n" and char != "`"):
                    break
                end += 1
            _blank(masked, at + 1, min(end, size))
            at = end + 1
        else:
            at += 1
    return "".join(masked), "".join(plain)


def _lists_take_constant(call: str) -> bool:
    """True when the call holds no literal `args` list, or each such list holds a spread (`...SW`, `*SW`): its switches then
    come from a constant beside it. A bare literal list names its own switches, so it must hold them itself."""
    for found in _LITERAL_ARGS.finditer(call):
        depth, end = 1, found.end()
        while end < len(call) and depth:
            depth += (call[end] in "([{") - (call[end] in ")]}")
            end += 1
        if not _SPREAD.search(call[found.end():end]):
            return False
    return True


def _call_inside(masked: str, start: int) -> slice:
    """The text between a call's `(` (just before `start`) and its matching `)`, or to the end when it never closes."""
    depth, end = 1, start
    while end < len(masked) and depth:
        depth += (masked[end] in "([{") - (masked[end] in ")]}")
        end += 1
    return slice(start, end - 1 if depth == 0 else end)


def _top_parts(masked: str, low: int, high: int) -> list:
    """The (start, end) of each comma-separated part of masked[low:high] that sits outside any bracket."""
    parts, depth, begin = [], 0, low
    for at in range(low, high):
        depth += (masked[at] in "([{") - (masked[at] in ")]}")
        if masked[at] == "," and depth == 0:
            parts.append((begin, at))
            begin = at + 1
    return parts + [(begin, high)]


def _statement_end(masked: str, start: int, lang: str) -> int:
    """The end of the statement that begins at `start`: the first `;` or line end outside any bracket, or the bracket that
    closes the enclosing block. A JS line end carries on when the line ends in an operator or the next line starts with
    one (`? a`, `: b`, `.then`), so a multi-line ternary is one statement. A Python line end carries on after `\\`."""
    depth, at, size = 0, start, len(masked)
    while at < size:
        char = masked[at]
        depth += (char in "([{") - (char in ")]}")
        if depth < 0 or (depth == 0 and char == ";"):
            return at
        if depth == 0 and char == "\n":
            before = masked[start:at].rstrip()
            after = masked[at:].lstrip()[:1]
            if lang == "py":
                if not before.endswith("\\"):
                    return at
            elif not ((before[-1:] and before[-1] in _CONTINUES) or (after and after in _STARTS)):
                return at
        at += 1
    return size


_CONTINUES = set("=?:+-*/%|&,<>!")
_STARTS = set("?:.+-*/%|&,<>")
_WORD = re.compile(r"(?<![\w$.])[A-Za-z_$][\w$]*")
_HOPS = 4          # how many names a program argument may pass through before the reader stops
_LOOKUPS = 24      # how many names one program argument may look up in all


def _first_element(masked: str, low: int, high: int):
    """The (start, end) of the first element when masked[low:high] is a list `[a, b]`, else the span itself."""
    stripped = masked[low:high].lstrip()
    if not stripped.startswith("["):
        return low, high
    begin = high - len(stripped) + 1
    inside = _call_inside(masked, begin)
    first = _top_parts(masked, inside.start, inside.stop)[0]
    return first


def _names_chrome(masked: str, plain: str, low: int, high: int, lang: str = "js", hops: int = _HOPS,
                  seen=None) -> bool:
    """True when the program argument at [low, high) names a Chrome or Chromium binary: the text says so, or a name in
    it is one that the script sets (`const bin = chromeBinary()`, `CHROME = "/.../Google Chrome"`) to a value that does. A
    value runs to the end of its statement, so a list, a call or a ternary spread over lines is read whole. A value that
    is a list is read at its first element, the program. Names are followed `_HOPS` deep and `_LOOKUPS` in all."""
    seen = set() if seen is None else seen
    low, high = _first_element(masked, low, high)
    if _CHROME_NAME.search(plain[low:high]):
        return True
    if hops <= 0:
        return False
    for word in _WORD.finditer(masked[low:high]):
        name = word.group(0)
        if name in seen or len(seen) >= _LOOKUPS:
            continue
        seen.add(name)
        for held in re.finditer(r"(?<![\w$.])" + re.escape(name) + r"\s*=(?![=>])\s*", masked):
            end = _statement_end(masked, held.end(), lang)
            if _names_chrome(masked, plain, held.end(), end, lang, hops - 1, seen):
                return True
    return False


def _spawn_hits(masked: str, plain: str, lang: str) -> list:
    """Every spawn of a Chrome binary in script text that lacks `--headless` or a keychain switch. The switches are read
    in the call's own text. A call that passes a name or a spread instead of a literal list takes them from a constant
    beside it, so all three in the text pass it. `--version` and `--help` open no browser."""
    hits = []
    for found in (_JS_SPAWN if lang == "js" else _PY_SPAWN).finditer(masked):
        inside = _call_inside(masked, found.end())
        low, high = inside.start, inside.stop
        first_low, first_high = _top_parts(masked, low, high)[0]
        listed = _ARGV_LIST.match(masked[first_low:first_high])
        if listed:   # Python: the program is the first element of the argv list
            list_low, list_high = first_low + listed.end(), masked.rfind("]", first_low, first_high)
            list_high = first_high if list_high < list_low else list_high
            program = _top_parts(masked, list_low, list_high)[0]
            rest = masked[list_low:list_high]
        else:
            program = (first_low, first_high)
            rest = masked[first_high + 1:high]
        if not _names_chrome(masked, plain, *program, lang):
            continue
        span = plain[inside]
        if all(flag in span for flag in _SPAWN_FLAGS) or _OPENS_NO_BROWSER.search(span):
            continue
        if listed or "[" in rest:
            takes_constant = bool(_SPREAD.search(rest))
        else:   # a name or a spread: Python's first argument is the whole argv, JS's is the program, so its argv is `rest`
            takes_constant = bool(rest.strip()) or lang == "py"
        if takes_constant and all(flag in plain for flag in _SPAWN_FLAGS):
            continue
        hits.append(re.sub(r"\s+", " ", found.group(0) + span.strip()[:60]))
    return hits


def _code_hits(text: str, lang: str) -> list:
    """Every launch in script text whose call carries no both switches, and every spawn of a Chrome binary that lacks
    them or `--headless`. Each hit reads as the call and its start of args."""
    masked, plain = _mask(text, lang)
    hits = _spawn_hits(masked, plain, lang) if lang in ("js", "py") else []
    found_all = list(_LAUNCH.finditer(masked))
    found_all += [f for f in _REQUIRE_LAUNCH.finditer(plain) if masked[f.start():f.start() + 7] == "require"]
    for found in found_all:
        inside = _call_inside(masked, found.end())
        span = plain[inside]
        if all(flag in span for flag in BROWSER_FLAGS):
            continue
        if (masked[inside].strip() and _lists_take_constant(masked[inside])
                and all(flag in plain for flag in BROWSER_FLAGS)):
            continue
        hits.append(re.sub(r"\s+", " ", found.group(0) + span.strip()[:60]))
    return hits


def _lang_of(path: str, text: str) -> str:
    """The language of a script file by its extension, or by the shebang of a file with none (bin/ tools). '' when none."""
    ext = os.path.splitext(path)[1].lower()
    if ext in _JS_EXT:
        return "js"
    if ext in _PY_EXT:
        return "py"
    if ext in _SH_EXT:
        return "sh"
    if not ext and text.startswith("#!"):
        first = text.split("\n", 1)[0]
        for word, lang in (("node", "js"), ("bun", "js"), ("deno", "js"), ("python", "py"),
                           ("bash", "sh"), ("zsh", "sh"), ("/sh", "sh")):
            if word in first:
                return lang
    return ""


def _interpreter_lang(word: str) -> str:
    return "py" if _PYTHON.match(word) else _INTERPRETERS.get(word, "")


def _program(tokens, index) -> int:
    """The index of the program a package runner starts, else `index`. `npx tsx -e`, `pnpm exec node -e` and
    `npx -p playwright node -e` start an interpreter. The first later token that is one is read as the program, so a
    flag's value never hides it. A runner that starts no interpreter keeps its own index."""
    if basename(tokens[index]) not in _RUNNERS:
        return index
    for at in range(index + 1, len(tokens)):
        word = basename(tokens[at])
        if _interpreter_lang(word) or word in _SHELLS:
            return at
    return index


def _cli_hit(tokens, index) -> str:
    """The Playwright CLI command that opens Chromium (it takes no Chromium switch), or the Puppeteer launch command."""
    word = basename(tokens[index])
    rest = tokens[index:]
    if not (word in _RUNNERS or word.startswith("node") or _PYTHON.match(word) or _pw_name(word)):
        return ""
    for at, token in enumerate(rest):
        if token.lstrip("-").startswith("@puppeteer/browsers") and rest[at + 1:at + 2] == ["launch"]:
            return "@puppeteer/browsers launch"
        if not _pw_name(token) or at + 1 >= len(rest) or rest[at + 1] not in _PW_CHROMIUM_COMMANDS:
            continue
        values = [rest[i + 1] for i, t in enumerate(rest[:-1]) if t in ("-b", "--browser")]
        values += [t.split("=", 1)[1] for t in rest if t.startswith("--browser=")]
        if any(v in _PW_OTHER_BROWSERS for v in values):
            continue
        return "playwright " + rest[at + 1]
    return ""


def _binary_hit(tokens, index) -> str:
    """A Chromium or Chrome binary run with no both switches. `--version` and `--help` open no browser."""
    word = basename(tokens[index])
    if not _BINARY.match(word.lower().replace(".exe", "")):
        return ""
    rest = tokens[index + 1:]
    if any(t in ("--version", "--help", "-v", "-h") for t in rest):
        return ""
    if all(any(t == flag or t.startswith(flag + "=") for t in rest) for flag in BROWSER_FLAGS):
        return ""
    return word


def _redirect_target(tokens) -> str:
    """The file a segment writes with `>` or `>>`, or the first file `tee` takes, when it is a script file, else ''."""
    names = [tokens[i + 1] for i, t in enumerate(tokens[:-1]) if t in (">", ">>", "1>", "1>>")]
    index = resolve_command(tokens)
    if index is not None and basename(tokens[index]) == "tee":
        names += [t for t in tokens[index + 1:] if not t.startswith("-")]
    return next((n for n in names if _lang_of(n, "")), "")


def command_hit(command: str, depth: int = 0) -> str:
    """Return the matched text when a shell command launches a Chromium with no mock keychain, else ''.

    Only a command position counts: an interpreter's script text (`node -e`, `python3 -c`, a heredoc fed to one),
    a script file the command writes (`cat > a.mjs <<EOF`, `echo ... > a.py`), the Playwright CLI, or a Chromium
    binary. `grep chromium.launch`, `echo` and a commit message name the text and run nothing. A script file
    that the command only runs is not read: the Write or Edit that made it was judged.
    """
    if depth > _DEPTH or not command:
        return ""
    kept, bodies = _split_heredocs(command)
    for _quote, body, header in bodies:
        for segment in split_segments(header):
            tokens = segment_tokens(segment) or []
            index = resolve_command(tokens) if tokens else None
            index = _program(tokens, index) if index is not None else None
            lang = _interpreter_lang(basename(tokens[index])) if index is not None else ""
            lang = lang or (_lang_of(_redirect_target(tokens), "") if tokens else "")
            if lang == "sh":
                hit = command_hit(body, depth + 1)
            elif lang:
                hit = next(iter(_code_hits(body, lang)), "")
            else:
                hit = ""
            if hit:
                return hit
    for segment in split_segments("\n".join(kept)):
        tokens = segment_tokens(segment) or []
        index = resolve_command(tokens) if tokens else None
        if index is None:
            continue
        hit = _cli_hit(tokens, index) or _binary_hit(tokens, index)
        if hit:
            return hit
        index = _program(tokens, index)
        word = basename(tokens[index])
        lang = _interpreter_lang(word)
        written = _redirect_target(tokens)
        if word in _SHELLS or word in ("eval",):
            inner = inline_script(tokens)
            hit = command_hit(inner, depth + 1) if inner else ""
        elif lang or written:
            lang = lang or _lang_of(written, "")
            hit = next((h for t in tokens[index + 1:] for h in _code_hits(t, lang)), "") if lang != "sh" else ""
        else:
            hit = ""
        if hit:
            return hit
    return ""


def file_hits(path: str, text: str) -> list:
    """The launches with no mock keychain that script text holds, for the file at `path`. A shell script is read as commands."""
    lang = _lang_of(path, text)
    if lang == "sh":
        hit = command_hit(text)
        return [hit] if hit else []
    return _code_hits(text, lang) if lang else []


def write_hit(path: str, old, new: str) -> str:
    """The first launch a write adds. `old` is the text the file holds now (None for a new file), `new` the text the
    call leaves. A launch that the file already held, spelled the same, is no addition: an edit elsewhere in the
    file passes, and so does an edit that gives the launch its switches."""
    added = collections.Counter(file_hits(path, new)) - collections.Counter(file_hits(path, old or ""))
    return next(iter(added), "")

# A BROWSER RUN, for the compile queue (decision machine-load-brake). Tools that queue themselves or that the owner's screens
# tooling runs: the guard lets them by, and the queue still counts them as browser runs.
_SELF_QUEUED = ("shoot", "check_designs.mjs")
_CODE_FLAGS = ("-c", "-e", "--eval", "-p", "--print")
_VALUE_FLAGS = ("-r", "--require", "--import", "--loader", "-W", "-X")
_WRAPPERS = ("verdict", "caffeinate")
# The most bytes of one script the reader takes: a bundled tool of many MB cost 48 s a call. A file over it starts nothing.
_READ_CAP = 1_000_000
_PW_SHOTS = ("screenshot", "pdf")   # Playwright CLI commands that run a browser to their end, on any engine
_SYNTAX_FLAG = re.compile(r"-[a-zA-Z]*n[a-zA-Z]*")   # a shell's `-n`, alone or bundled: it reads the script and runs nothing
_FUNCTION = re.compile(r"^\s*(?:function\s+)?[\w-]+\s*\(\s*\)\s*")
_JS_IMPORT = re.compile(r"""(?:\bfrom|\bimport|\bimport\s*\(|\brequire\s*\()\s*(['"])((?:\.{1,2})?/[^'"\n]*)\1""")
_PY_IMPORT = re.compile(r"^[ \t]*(?:from[ \t]+(\.*[\w.]*)[ \t]+import[ \t]|import[ \t]+([\w.]+(?:[ \t]*,[ \t]*[\w.]+)*))", re.M)


def _read(path: str):
    """The text of a regular file of `_READ_CAP` bytes at most, else None: a file that is not read says nothing."""
    try:
        if not os.path.isfile(path) or os.path.getsize(path) > _READ_CAP:
            return None
        with open(path, encoding="utf-8", errors="replace") as handle:
            return handle.read()
    except (OSError, ValueError):
        return None


def _launches(text: str, lang: str) -> bool:
    """True when script text starts a browser in live code: a launch call, or a spawn of a Chrome binary."""
    if "launch" not in text and not _CHROME_NAME.search(text):   # the cheap first pass: most scripts need no mask
        return False
    masked, plain = _mask(text, lang)
    if _LAUNCH.search(masked) or any(masked[f.start():f.start() + 7] == "require" for f in _REQUIRE_LAUNCH.finditer(plain)):
        return True
    seen = set()   # one set for the file, so `_LOOKUPS` bounds its rescans however many spawns it holds
    spawns = _JS_SPAWN if lang == "js" else _PY_SPAWN
    for found in spawns.finditer(masked):
        inside = _call_inside(masked, found.end())
        low, high = _top_parts(masked, inside.start, inside.stop)[0]
        if _names_chrome(masked, plain, low, high, lang, seen=seen) and not _OPENS_NO_BROWSER.search(plain[inside]):
            return True
    return False


def _imports(text: str, lang: str, folder: str):
    """(where the import starts, the file it names) for each literal import of `text` that names a file beside it."""
    if lang == "js":
        for found in _JS_IMPORT.finditer(text):
            base = os.path.join(folder, found.group(2))
            for tail in ("", ".mjs", ".js", ".cjs", ".ts", "/index.js"):
                if os.path.isfile(base + tail):
                    yield found.start(), base + tail
                    break
        return
    for found in _PY_IMPORT.finditer(text):
        for name in (found.group(1) or found.group(2)).split(","):
            name = name.strip()
            dots = len(name) - len(name.lstrip("."))
            base = os.path.join(folder, *[".."] * max(0, dots - 1), *[part for part in name.split(".") if part])
            for path in (base + ".py", os.path.join(base, "__init__.py")):
                if os.path.isfile(path):
                    yield found.start(), path
                    break


def _file_starts_browser(path: str, lang: str, cwd, exempt: bool, hop: bool) -> bool:
    """True when the script at `path` starts a browser, itself or (`hop`) through one literal import or source."""
    text = _read(path)
    if text is None:
        return False
    if not lang:
        lang = _lang_of(path, text)
    if lang == "sh":
        return bool(browser_run_hit(text, cwd, exempt, hop=hop, files=False))
    if lang not in ("js", "py"):
        return False
    if _launches(text, lang):
        return True
    if not hop:
        return False
    for at, target in _imports(text, lang, os.path.dirname(path)):
        if _file_starts_browser(target, lang, cwd, exempt, False):
            masked, plain = _mask(text, lang)
            if masked[at:at + 4] == text[at:at + 4]:   # the import is live code, not text in a string or a comment
                return True
    return False


def _run_index(tokens):
    """The index of the program a segment runs, past wrappers and package runners, else None."""
    index = resolve_command(tokens) if tokens else None
    while index is not None and basename(tokens[index]) in _WRAPPERS and index + 1 < len(tokens):
        index += 1
    return None if index is None else _program(tokens, index)


def _playwright_shot(tokens) -> str:
    """The Playwright CLI screenshot or pdf command of a segment, else ''."""
    index = resolve_command(tokens) if tokens else None
    if index is None:
        return ""
    word = basename(tokens[index])
    if not (word in _RUNNERS or word.startswith("node") or _PYTHON.match(word) or _pw_name(word)):
        return ""
    rest = tokens[index:]
    return next(("playwright " + after for token, after in zip(rest, rest[1:]) if _pw_name(token) and after in _PW_SHOTS), "")


def _syntax_only(program: str, rest) -> bool:
    """True when the interpreter only checks the script's syntax: `node --check`, `bash -n`."""
    options = list(itertools.takewhile(lambda t: t.startswith("-"), rest))
    if program in _SHELLS:
        return any(_SYNTAX_FLAG.fullmatch(t) for t in options)
    return program in ("node", "nodejs") and ("--check" in options or "-c" in options)


def browser_run_hit(command: str, cwd=None, exempt: bool = True, depth: int = 0, hop: bool = True, files: bool = True) -> str:
    """The matched text when a shell command starts a browser, else ''. Read: a headless Chrome binary, inline launch code,
    and `node|python|bash FILE` where FILE, or a file it imports or sources by a literal path (one hop), starts one.
    Comments and strings start nothing. A file that cannot be read starts nothing, and with no `cwd` no file is read.
    `exempt` lets by the tools of `_SELF_QUEUED`; the compile queue passes False. `hop` and `files` bound the reads."""
    if depth > _DEPTH or not command:
        return ""
    kept, bodies = _split_heredocs(command)
    for _quote, body, header in bodies:
        for segment in split_segments(header):
            tokens = segment_tokens(segment) or []
            index = _run_index(tokens)
            if index is None:
                continue
            word = basename(tokens[index])
            if word in _SHELLS:
                hit = browser_run_hit(body, cwd, exempt, depth + 1, hop, files)
                if hit:
                    return hit
            elif _interpreter_lang(word) and _launches(body, _interpreter_lang(word)):
                return "browser code fed to " + word
    for segment in split_segments("\n".join(kept)):
        tokens = segment_tokens(_FUNCTION.sub("", segment)) or []
        index = _run_index(tokens)
        if index is None:
            continue
        shot = _playwright_shot(segment_tokens(segment) or [])
        if shot:
            return shot
        word = basename(tokens[index])
        program = word[:-4] if word.lower().endswith(".exe") else word
        rest = tokens[index + 1:]
        if word == "cd" and rest and cwd:
            cwd = os.path.join(cwd, os.path.expanduser(rest[0]))
            continue
        if not exempt and program in _SELF_QUEUED:
            return program
        if _BINARY.match(program.lower()):
            if any(t.startswith("--headless") for t in rest) and not any(t in ("--version", "--help") for t in rest):
                return "headless " + program
            continue
        if _syntax_only(program, rest):
            continue
        if program in _SHELLS or program == "eval":
            inner = inline_script(tokens)
            if inner:
                hit = browser_run_hit(inner, cwd, exempt, depth + 1, hop, files)
                if hit:
                    return hit
                continue
        lang = "sh" if program in _SHELLS or program in (".", "source") else _interpreter_lang(program)
        if not lang:
            continue
        at = 1 if program in ("bun", "deno") and rest[:1] == ["run"] else 0
        while at < len(rest) and rest[at].startswith("-") and rest[at] != "-m":
            if rest[at] in _CODE_FLAGS and lang != "sh":
                if at + 1 < len(rest) and _launches(rest[at + 1], lang):
                    return "browser code in %s %s" % (program, rest[at])
                at = len(rest)
            else:
                at += 2 if rest[at] in _VALUE_FLAGS else 1
        if at >= len(rest) or rest[at] == "-m":
            continue
        name = basename(rest[at])
        if name in _SELF_QUEUED:
            if exempt:
                continue
            return name
        sourced = program in (".", "source")
        if not cwd or not (hop if sourced else files):
            continue
        path = os.path.join(cwd, os.path.expanduser(rest[at]))
        if _file_starts_browser(path, lang, cwd, exempt, hop and not sourced):
            return "%s %s, which starts a browser" % (program, rest[at])
    return ""


# The installer swaps the next line for `INSTALL_ID = "<id>"` at copy time; guard.py compares the
# ids across the modules it loads. In the repo it stays a comment, which counts as a match.
# INSTALL_ID = "uninstalled"
