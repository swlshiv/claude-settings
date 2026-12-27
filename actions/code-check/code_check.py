#!/usr/bin/env python3
"""code-check: one type check and one bug lint per language, read from lint/code_check_standard.json (the one home of the table).
    python3 code_check.py [--root DIR] [--base REF] [--main REF] [--list-lines]
Ruff runs the python lint cell's `select`, unless a tracked ruff config names select, extend-select, ignore or
extend-ignore: then the repo's own.
Fails when a tracked file has a language with no row, when a row is malformed, when a tool finds a bug, or when the
repo's mypy list (.code-check.json, "mypy_modules") lost a module since --base or since --main, the current default
branch (the exclude list likewise only shrinks). A module renamed since that ref must be listed at its new path.
Against main, only entries the branch's merge-base with main also holds count, so a branch merely behind main passes.
Known limit: a move whose edits fall below git's 50% rename similarity reads as a plain delete and may leave the list.
Rare false alarm: a deleted module paired by git with an unrelated, similar new file reads as a rename.
Tools are pinned in lint/code_check_standard.json and run through pipx or npx. Astro projects are checked by astro-check, the
@astrojs/check CLI that `astro check` calls. CODE_CHECK_TOOLS=path runs the tools already on PATH instead (tests,
a dev machine). The javascript typecheck layer runs tsc over the tracked .mjs files and keeps only broken imports of
a relative specifier, extensionless relative imports, TypeScript-only syntax and syntax errors ("mjs-imports"); checkJs is on for
import diagnostics only, and type errors are dropped. The tracked .js and .cjs files are not read, and a line says so.
The jsx layer ("jsx-imports") runs the same filter over the .jsx files, resolved as a bundler does, so an import of a file
that exists (a stylesheet, an image) is not a problem. Formatter layers are skipped until o2 (one layout) lands; their rows say so.
It also runs lint/check_comment_narration.py (rule building-comments-say-why) on the Python, JS/TS, Astro, Swift and shell lines the change adds
since --base, minus the exclude folders. It reads the lint/ and hooks/ folders of the repo the action is pinned to,
which GitHub fetches whole at the pinned sha.
--list-lines (off by default; decision source-prose-lint-ships-dark) also runs lint/check_list_lines.py on the Python and shell
lists the change adds an item to, against --base, minus the exclude folders. The action.yml has no input for it yet.
The .code-check.json key "scope_before_subject": true (off by default) runs the P7 check (decision test-practices P7) on the
JS/TS test lines the change adds: an `if` or `for` that probes whether the subject is there (count, isVisible, querySelector) and
holds the only assert is a row `<path>:<line>: scope-before-subject: ...`. `// scope-ok: <reason>` on the line keeps it."""
import argparse, json, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = ".code-check.json"
ZERO = "0" * 40
# The edit each unread row ends with (decision ci-unknown-is-red).
HISTORY_EDIT = ("set fetch-depth: 0 on this job's checkout step (in a public repo, add filter: blob:none to keep it quick). "
                "After a force push the old commit is gone: the next push clears it")
REFETCH_EDIT = "rerun this job; if it fails again, remove filter: blob:none from its checkout step"
FILE_EDIT = ("mend the named file so that it parses and is UTF-8; if the file is right, the reader in claude-settings "
             "lint/check_comment_narration.py is wrong, so report it there")
COPY_EDIT = "use the whole action: swlshiv/claude-settings/actions/code-check@stable"
# The events whose run always has a base commit, so an empty one is the caller's fault.
BASE_EVENTS = ("pull_request", "merge_group")
# A copy of lint/compliance_probes.py CI_BASE_VALUE, which is too much to import into every run of the action. A case in
# test_action.py holds the two equal.
BASE_VALUE = ("${{ github.event.pull_request.base.sha || github.event.merge_group.base_sha || "
              "github.event.before }}")
NO_BASE = "%s: skipped, no base commit, so there is no added line to judge"


def sh(cmd, cwd, text=True):
    # shell=False never finds a launcher held only as a .cmd shim (npx.cmd on Windows), so resolve a bare name through PATH.
    found = shutil.which(cmd[0]) if cmd and os.path.basename(cmd[0]) == cmd[0] else None
    if found:
        cmd = [found] + list(cmd[1:])
    # nowindow: runs on a Linux CI runner and in the local ready checks; the action may be used without hooks/_nowindow.py
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=text)


def red_in_ci(line, edit):
    """The failures for a read that could not be made. With env CI set it is red and ends with the edit that clears it
    (decision ci-unknown-is-red); else the line is printed and fails nothing."""
    if os.environ.get("CI"):
        return ["%s. To clear it: %s" % (line, edit)]
    print(line)
    return []


def history_edit(root, base):
    """HISTORY_EDIT when the clone lacks the base commit or its merge-base with HEAD, else None."""
    if commit(root, base) is None or sh(["git", "merge-base", base, "HEAD"], root).returncode:
        return HISTORY_EDIT
    return None


def read_edit(root, base, said):
    """The edit that clears a helper's unread diff or file, from what it said."""
    edit = history_edit(root, base)
    if edit:
        return edit
    standard = os.path.join(HERE, "..", "..", "lint", "code_check_standard.json")
    if os.path.normpath(standard) in said or os.path.realpath(standard) in said:
        return COPY_EDIT
    if "cannot read:" in said or os.path.isfile(os.path.join(root, said.split(": ")[0])):
        return FILE_EDIT
    return REFETCH_EDIT


def not_in_copy(check, path):
    return red_in_ci("%s: unknown, %s is not in this copy of the action" % (check, path), COPY_EDIT)


COMMENT_CHECK = os.path.join(HERE, "..", "..", "lint", "check_comment_narration.py")


def comment_check(root, base, exclude):
    """Failures from the comment check on lines added since base. No base is a skip; an unread diff or file is unknown,
    red in CI. The check is the one in lint/, run as a child, so it has one home."""
    if not base or base == ZERO:
        print(NO_BASE % "comment check")
        return []
    if not os.path.isfile(COMMENT_CHECK):
        return not_in_copy("comment check", os.path.normpath(COMMENT_CHECK))
    cmd = [sys.executable, COMMENT_CHECK, "--base", base] + ["--exclude=" + e for e in exclude if e.strip().strip("/")]
    p = sh(cmd, root)
    if p.returncode == 0:
        print("comment check: pass")
        return []
    rows = [r for r in p.stdout.splitlines() if r.strip()]
    err = (p.stderr.strip().splitlines() or ["exit %d" % p.returncode])[-1]
    hits = ["comment check: %s" % r for r in rows]
    if p.returncode == 2:  # an unread file ends the run, but hits found before it still fail
        return hits + red_in_ci("comment check: unknown, %s" % err, read_edit(root, base, err.replace("UNKNOWN: ", "", 1)))
    if p.returncode == 1 and rows:
        return hits
    # Exit 3 is the node tool failing to run; exit 1 with no hit row is a crash. Neither is a verdict, so neither is
    # a clean diff.
    return hits + ["comment check could not run: %s" % err.replace("COULD NOT RUN: ", "", 1)]


LIST_LINES_CHECK = os.path.join(HERE, "..", "..", "lint", "check_list_lines.py")


def list_lines_check(root, base, exclude):
    """Failures from the list-lines check on the lists the change adds an item to, behind the dark switch --list-lines
    (decision source-prose-lint-ships-dark). No base is a skip. The check is the one in lint/, run as a child; its
    `unknown:` line is red in CI, and its `not read:` lines never fail."""
    if not base or base == ZERO:
        print(NO_BASE % "list-lines check")
        return []
    if not os.path.isfile(LIST_LINES_CHECK):
        return not_in_copy("list-lines check", os.path.normpath(LIST_LINES_CHECK))
    cmd = [sys.executable, LIST_LINES_CHECK, "--root", root, "--base", base] + ["--exclude=" + e for e in exclude if e.strip().strip("/")]
    p = sh(cmd, root)
    rows = [r for r in p.stdout.splitlines() if r.strip()]
    info = [r for r in rows if r.startswith("not read:") or (p.returncode == 0 and r.startswith("unknown:"))]
    for r in info:
        print("list-lines check: %s" % r)
    if p.returncode == 0:
        if not info:
            print("list-lines check: pass")
        return []
    hits = [r for r in rows if r not in info]
    if p.returncode == 1 and hits:
        out = []
        for r in hits:
            if r.startswith("unknown: "):
                said = r[len("unknown: "):]
                out += red_in_ci("list-lines check: unknown, %s" % said, read_edit(root, base, said))
            else:
                out.append(r)
        return out
    err = (p.stderr.strip().splitlines() or ["exit %d" % p.returncode])[-1]
    return hits + ["list-lines check could not run: %s" % err]


SCOPE_KEY = "scope_before_subject"
SCOPE_MARK = re.compile(r"//\s*scope-ok:\s*\S")
SCOPE_PROBE = re.compile(r"\.(?:count|all)\s*\(\s*\)|\.(?:isVisible|isHidden)\s*\(|(?<![\w$])querySelector\s*\(")
SCOPE_ABSENT_COUNT = re.compile(r"\.count\s*\(\s*\)\s*\)?\s*(?:(?:===?|<=)\s*0(?![\w.])|<\s*1(?![\w.]))")
SCOPE_CONTROL = {"if", "for", "while", "switch", "catch", "with"}
SCOPE_RETURN = re.compile(r"\{?\s*return\b[^;{}]*;?\s*\}?\Z")
SCOPE_WORD = re.compile(r"[A-Za-z_$][\w$]*")
SCOPE_EXIT = re.compile(r"(?<![\w$.])(?:return|throw)\b[^;{}]*;?\s*\}?\Z")
SCOPE_RECEIVER = re.compile(r"([A-Za-z_$][\w$]*)\s*\.\s*(?:count|all|isVisible|isHidden)\s*\(|"
                            r"(?<![\w$])querySelector\s*\(\s*([A-Za-z_$][\w$]*)")
SCOPE_LITERAL = re.compile(r"""\(\s*(['"`])(.+?)\1""")


def lint_homes():
    """(find_time_pinned, check_comment_narration) from the lint/ of the repo this action is pinned to, or None when
    that copy lacks them. They hold the JS masker and test-path rule, and the added-line reader, so this check has no scanner copy."""
    lint = os.path.join(HERE, "..", "..", "lint")
    for p in (os.path.join(lint, "..", "hooks"), lint):
        if p not in sys.path:
            sys.path.insert(0, p)
    try:
        import find_time_pinned, check_comment_narration
    except ImportError:
        return None
    return find_time_pinned, check_comment_narration


def match_close(text, i):
    """Index of the bracket that closes the one at text[i], or -1. text is masked, so no string or comment holds one."""
    pairs, stack = {"(": ")", "[": "]", "{": "}"}, []
    for k in range(i, len(text)):
        c = text[k]
        if c in pairs:
            stack.append(pairs[c])
        elif c in ")]}":
            if not stack or stack.pop() != c:
                return -1
            if not stack:
                return k
    return -1


def statement_end(text, i):
    """Index after the statement that starts at or after text[i]: a block, an if with its else, a loop, or up to `;`."""
    i = len(text) - len(text[i:].lstrip())
    if text.startswith("{", i):
        close = match_close(text, i)
        return len(text) if close < 0 else close + 1
    head = SCOPE_WORD.match(text, i)
    if head and head.group() in ("if", "for", "while"):
        paren = text.find("(", i)
        close = match_close(text, paren) if paren >= 0 else -1
        if close < 0:
            return len(text)
        end = statement_end(text, close + 1)
        rest = text[end:].lstrip()
        if head.group() == "if" and re.match(r"else(?![\w$])", rest):
            return statement_end(text, len(text) - len(rest) + 4)
        return end
    depth = 0
    for k in range(i, len(text)):
        c = text[k]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth < 0:
                return k
        elif c == ";" and depth == 0:
            return k + 1
    return len(text)


def enclosing_function(text, at):
    """(start, end) of the body of the innermost function around text[at], or the whole text."""
    stack = []
    for k in range(at):
        if text[k] == "{":
            stack.append(k)
        elif text[k] == "}" and stack:
            stack.pop()
    for b in reversed(stack):
        before = text[:b].rstrip()
        if before.endswith("=>"):
            return b + 1, match_close(text, b)
        if before.endswith(")"):
            k, depth = len(before) - 1, 0
            while k >= 0:
                depth += (before[k] == ")") - (before[k] == "(")
                if depth == 0:
                    break
                k -= 1
            word = re.search(r"([A-Za-z_$][\w$]*)\s*\Z", before[:k])
            if not (word and word.group(1) in SCOPE_CONTROL):
                return b + 1, match_close(text, b)
    return 0, len(text)


def guard_subject(src, header_at, close, header):
    """(label, pattern) for the subject a guard probes, or ("", None). The selector literal is the subject when the header has
    one; else the receiver of the probe (`rows` in `rows.count()`), or the variable handed to querySelector. The pattern finds
    that subject in an assert: the exact quoted selector, or the whole variable name, never a part of a longer name."""
    arg = SCOPE_LITERAL.search(src, header_at, close)
    if arg:
        return arg.group(2), re.compile(r"""(['"`])%s\1""" % re.escape(arg.group(2)))
    named = SCOPE_RECEIVER.search(src[header_at:close])
    word = named.group(1) or named.group(2) if named else ""
    return word, re.compile(r"(?<![\w$])%s(?![\w$])" % re.escape(word)) if word else None


def scope_findings(src, added, masker, assert_call):
    """[(line, why)] for each `if` (an `else if` too) or `for` on an added line that makes an assert depend on the subject
    being present. The guard is a probe (count, isVisible, isHidden, querySelector, all) in the header. Flagged: the body
    asserts and nothing on the probe-false path asserts, and no assert earlier in the same function names the guard's
    subject. The probe-false path is the else branch; with no else it runs on to the code after, which counts only when the
    body returns or throws (the either/or shape), since an assert after on another subject is no scope assert. An absent
    form (`=== 0`, `!count`) has its body as the absent path: it is flagged when that body asserts nothing and the present
    path does (the else branch, or the code after a bare `return`)."""
    comments = []
    text = masker(src, comments)
    starts = [m.end() for m in re.finditer(r"\n", src)]
    line_of = lambda k: sum(1 for s in starts if s <= k) + 1
    marked = {line_of(a) for a, b in comments if SCOPE_MARK.match(src, a, b)}
    out = []
    for m in re.finditer(r"(?<![\w$.])(if|for)\s*\(", text):
        line = line_of(m.start())
        if line not in added or line in marked:
            continue
        close = match_close(text, m.end() - 1)
        header = text[m.end():close] if close > 0 else ""
        probe = SCOPE_PROBE.search(header)
        if close < 0 or not probe:
            continue
        body_start = close + 1
        end = statement_end(text, body_start)
        body = text[body_start:end]
        else_at = re.match(r"\s*else(?![\w$])", text[end:]) if m.group(1) == "if" else None
        if else_at:
            else_end = statement_end(text, end + else_at.end())
            elsepart, end = text[end + else_at.end():else_end], else_end
        else:
            elsepart = None
        lo, hi = enclosing_function(text, m.start())
        lead = header.lstrip("( ")
        parity = (lead.startswith("!") and not lead.startswith("!=")) + bool(SCOPE_ABSENT_COUNT.search(header)) \
            + bool(re.search(r"\.isHidden\s*\(", header))
        after = text[end:hi]
        if m.group(1) == "if" and parity % 2 == 1:
            if assert_call.search(body):
                continue
            if elsepart is None:
                if not SCOPE_RETURN.match(body.strip()) or not assert_call.search(after):
                    continue
            elif not assert_call.search(elsepart):
                continue
        else:
            either_or = m.group(1) == "if" and SCOPE_EXIT.search(body.strip()) and assert_call.search(after)
            if not assert_call.search(body) or (elsepart and assert_call.search(elsepart)) or either_or:
                continue
        key, named = guard_subject(src, m.end(), close, header)
        if named and any(named.search(src[a.start():match_close(text, a.end() - 1) + 1])
                         for a in assert_call.finditer(text, lo, m.start()) if match_close(text, a.end() - 1) > 0):
            continue
        out.append((line, "the %s tests whether %s is there, so its assert is skipped when it is absent; assert it first "
                          "(count > 0, mustHave), or mark the line `// scope-ok: <reason>`" % (m.group(1), key or "the subject")))
    return out


def scope_before_subject_check(root, base, exclude):
    """Failures from the scope-before-subject check (decision test-practices P7: assert the scope before the subject), behind
    the `scope_before_subject` key of .code-check.json (off by default). It reads the JS and TS test files for an added `if`
    or `for` whose header probes the subject and whose assert the absent subject skips. An `if` line that ends
    `// scope-ok: <reason>` is kept. Python and Swift are not read. No base is a skip; a base or file that cannot be read is
    unknown, red in CI."""
    if not base or base == ZERO:
        print(NO_BASE % "scope-before-subject check")
        return []
    homes = lint_homes()
    if homes is None:
        return not_in_copy("scope-before-subject check", "lint/")
    pinned, narration = homes
    assert_call = re.compile(pinned.JS_ASSERT.pattern + r"|(?<![\w$.])mustHave\s*\(")
    try:
        added = narration.added_lines(base, None, tuple(e for e in exclude if e.strip().strip("/")), cwd=root,
                                      classify=lambda rel: "js" if pinned.kind_of(rel) == "js" else None)
    except narration.Unread as e:
        said = " ".join(str(e).split())
        return red_in_ci("scope-before-subject check: unknown, %s" % said, read_edit(root, base, said))
    rows = []
    for rel in sorted(added):
        try:
            with open(os.path.join(root, rel), encoding="utf-8") as f:
                src = f.read()
        except (OSError, UnicodeDecodeError) as e:
            rows += red_in_ci("scope-before-subject check: unknown, %s: %s" % (rel, e), FILE_EDIT)
            continue
        rows += ["%s:%d: scope-before-subject: %s" % (rel, n, why)
                 for n, why in scope_findings(src, added[rel][1], pinned.mask_js, assert_call)]
    if not rows:
        print("scope-before-subject check: pass")
    return rows


def load_standard():
    with open(os.path.join(HERE, "..", "..", "lint", "code_check_standard.json"), encoding="utf-8") as f:
        return json.load(f)


RUNNER_DATA = {"ruff": "select"}  # the one key a runner's cell may hold beside `run`


def table_problems(std, runners):
    """Every language row has every layer: a known runner or a one-line skip reason."""
    out = []
    for name, row in std["languages"].items():
        if not (row.get("extensions") or row.get("shebangs")):
            out.append("row %s names no extension and no shebang" % name)
        for layer in std["layers"]:
            cell = row.get(layer)
            extra = RUNNER_DATA.get(cell.get("run")) if isinstance(cell, dict) else None
            if not isinstance(cell, dict) or len(set(cell) - {extra}) != 1:
                out.append("row %s: layer %s needs one of run or skip" % (name, layer))
            elif "run" in cell and cell["run"] not in runners:
                out.append("row %s: layer %s names unknown runner %s" % (name, layer, cell["run"]))
            elif "skip" in cell and (not str(cell["skip"]).strip() or "\n" in cell["skip"]):
                out.append("row %s: layer %s skip needs a one-line reason" % (name, layer))
    return out


def tracked(root, exclude):
    """(files, problem): problem is a `could not start` line when git cannot list the files, since an empty list would PASS having checked nothing."""
    try:
        p = sh(["git", "ls-files", "-z"], root, text=False)
    except OSError as e:
        return [], "git could not start: ls-files: %s" % e
    if p.returncode:
        said = p.stderr.decode("utf-8", "replace").strip().splitlines()
        return [], "git could not start: ls-files exited %d: %s" % (p.returncode, said[0][:300] if said else "no message")
    names = [n for n in p.stdout.decode("utf-8", "replace").split("\0") if n and os.path.isfile(os.path.join(root, n))]
    return [n for n in names if not any(n.startswith(x) for x in exclude)], None


def report(failures):
    for f in failures:
        print(f)
        if f and not f.startswith((" ", "\t")):
            print("::error title=code-check::%s" % f.replace("\n", " ").replace("%", "%25"))
    print("code-check: %s" % ("FAIL, %d problems" % len(failures) if failures else "PASS"))
    return 1 if failures else 0


def interpreter(root, name):
    """The interpreter a script's shebang names, version digits dropped, or None with no shebang."""
    with open(os.path.join(root, name), "rb") as f:
        first = f.readline(200).decode("utf-8", "replace").strip()
    if not first.startswith("#!"):
        return None
    words = [w for w in first[2:].split() if not w.startswith("-") and os.path.basename(w) != "env"]
    return re.sub(r"[\d.]+$", "", os.path.basename(words[0])) if words else ""


def classify(root, files, std):
    """Returns ({language: [files]}, [files with no row])."""
    by_ext, by_shebang = {}, {}
    for lang, row in std["languages"].items():
        by_ext.update({e: lang for e in row["extensions"]})
        by_shebang.update({s: lang for s in row["shebangs"]})
    skip = set(std["not_code"]["extensions"])
    found, missing = {}, []
    for n in files:
        base = os.path.basename(n)
        ext = os.path.splitext(base)[1].lower() or (base.lower() if base.startswith(".") else "")
        if ext in by_ext:
            found.setdefault(by_ext[ext], []).append(n)
        elif ext in skip:
            continue
        elif ext:
            missing.append(n)
        else:
            shebang = interpreter(root, n)
            if shebang is None:
                continue
            if shebang in by_shebang:
                found.setdefault(by_shebang[shebang], []).append(n)
            else:
                missing.append(n)
    return found, missing


def commit(root, ref):
    """The commit a ref names, or None when it is empty or not in this clone."""
    if not ref or ref == ZERO:
        return None
    p = sh(["git", "rev-parse", "--verify", "--quiet", ref + "^{commit}"], root)
    return p.stdout.strip() if p.returncode == 0 else None


class Unread(Exception):
    """git failed to read what the ref holds, as when a `filter: blob:none` clone cannot fetch an old file."""


def unread(label, p):
    said = " ".join(p.stderr.split()) or "git exit %d" % p.returncode
    return Unread("list shrink check unknown: %s: %s. To clear it: %s" % (label, said, REFETCH_EDIT))


def shrink_unread(why):
    """A ref the shrink check cannot compare with: Unread in CI, else a printed line."""
    rows = red_in_ci("code-check: list shrink check unknown: %s" % why, HISTORY_EDIT)
    if rows:
        raise Unread(rows[0])


def base_config(root, base, label="base"):
    """The ref's .code-check.json as a dict, or None: the ref lacks the file, no ref was given (a skip), or the clone
    lacks it (unknown). Raises Unread when git cannot say or cannot read the file, and in CI when the clone lacks the ref."""
    # A main of `origin/` is what the action sends when the event names no default branch.
    if not base or base == ZERO or base.endswith("/"):
        print("code-check: list shrink check against %s: skipped, no %s commit to compare with" % (label, label))
        return None
    if commit(root, base) is None:
        shrink_unread("%s %s is not in this clone" % (label, base))
        return None
    old = sh(["git", "show", "%s:%s" % (base, CONFIG)], root)
    if old.returncode == 0:
        return json.loads(old.stdout)
    listed = sh(["git", "ls-tree", "--full-tree", "--name-only", base, "--", CONFIG], root)
    if listed.returncode == 0 and not listed.stdout.strip():
        return None  # first adoption
    raise unread("%s %s" % (label, CONFIG), old)


def main_config(root, main):
    """main's config cut to what the branch's fork point also holds, and the fork point, or (None, None) when
    there is none to compare. A loss counts against main only when the merge-base lists it too; else the branch is just behind
    main and a merge keeps main's entry. An exclude entry main dropped after the fork counts as still there."""
    cfg = base_config(root, main, "main")
    if cfg is None:
        return None, None
    p = sh(["git", "merge-base", main, "HEAD"], root)
    if p.returncode:
        shrink_unread("main %s shares no merge-base with HEAD" % main)
        return None, None
    fork = p.stdout.strip()
    at_fork = base_config(root, fork, "merge-base") or {}
    held = at_fork.get("mypy_modules", [])
    return {"mypy_modules": [m for m in cfg.get("mypy_modules", []) if m in held],
            "exclude": cfg.get("exclude", []) + at_fork.get("exclude", [])}, fork


def renames(root, ref):
    """{old path: new path} for files git sees renamed between ref and the working tree, so it holds pre-commit."""
    p = sh(["git", "diff", "-M", "--name-status", "-z", "--diff-filter=R", ref], root)
    if p.returncode:  # rename detection reads old files; no answer is not "no renames"
        raise unread("renames since %s" % ref, p)
    words = p.stdout.split("\0")
    return {words[i + 1]: words[i + 2] for i in range(0, len(words) - 2, 3) if words[i].startswith("R")}


def list_problems(old, cfg, files, moved=None):
    """Both lists only shrink. A module may leave mypy_modules once its file is gone, unless git saw it renamed
    (moved: {old: new}); then the new path must be listed. exclude may only lose entries."""
    if old is None:
        return []
    moved = moved or {}
    now = cfg.get("mypy_modules", [])
    lost = [m for m in old.get("mypy_modules", []) if m not in now]
    out = ["mypy list shrank: %s left %s while the file still exists; the list only grows" % (m, CONFIG)
           for m in lost if m in files]
    for m in lost:
        new = moved.get(m)
        if m in files or not new or new in now:
            continue
        if new in files and new.endswith((".py", ".pyi")):
            out.append("mypy list lost %s, renamed to %s; list %s in %s" % (m, new, new, CONFIG))
        else:
            # Listing the new path cannot work: tracked() drops excluded paths, and mypy checks only Python.
            out.append("mypy list lost %s, renamed to %s, which mypy cannot check (excluded or not Python); "
                       "move it back, or out of the excluded folder" % (m, new))
    out += ["exclude grew: %s is new in %s; the list only shrinks" % (e, CONFIG)
            for e in cfg.get("exclude", []) if e not in old.get("exclude", [])]
    return out


class Command(list):
    """A command line that remembers how much of it launches the tool. Adding arguments keeps that, so execute can ask the
    launcher alone for its version."""

    def __init__(self, items, launcher):
        super().__init__(items)
        self.launcher = launcher

    def __add__(self, other):
        return Command(list(self) + list(other), self.launcher)


def tool(std, name):
    version = std["tools"][name]
    if os.environ.get("CODE_CHECK_TOOLS") == "path":
        # A tool on PATH needs no fetch: it starts or raises FileNotFoundError, so a plain list, which execute never probes.
        return {"shellcheck-py": ["shellcheck"], "typescript": ["tsc"], "@astrojs/check": ["astro-check"]}.get(name, [name])
    elif name == "typescript":
        launch = ["npx", "--yes", "-p", "typescript@" + version, "tsc"]
    elif name == "@astrojs/check":
        launch = ["npx", "--yes", "-p", "@astrojs/check@" + version, "-p", "typescript@" + std["tools"]["typescript"], "astro-check"]
    elif name == "shellcheck-py":
        launch = ["pipx", "run", "--spec", "shellcheck-py==" + version, "shellcheck"]
    else:
        launch = ["pipx", "run", "%s==%s" % (name, version)]
    return Command(launch, len(launch))


FALLBACK_CHUNK_CHARS = 20000  # the cut when hooks/cmdline_chunks.py cannot be imported: under the 32,767 of a Windows command line  # time-pinned-ok: the cut below the Windows command-line limit, used only when hooks/cmdline_chunks.py cannot be imported
LAUNCHER_SLACK = 1000  # room for sh to resolve a bare launcher name to a longer path through PATH


def chunked(prefix, files):
    """`files` cut, in order, into lists that each fit one command line after `prefix` (the launcher and flags). The cut is
    hooks/cmdline_chunks.py of the repo this action is pinned to, which GitHub fetches whole; a copy without it cuts at
    FALLBACK_CHUNK_CHARS of path text."""
    sys.path.insert(0, os.path.join(HERE, "..", "..", "hooks"))
    try:
        import cmdline_chunks
    except ImportError:
        out, size = [], 0
        for f in files:
            if not out or size + len(f) + 1 >= FALLBACK_CHUNK_CHARS:
                out.append([])
                size = 0  # time-pinned-ok: a running character count restarts at zero, not a limit
            out[-1].append(f)
            size += len(f) + 1
        return out
    finally:
        sys.path.pop(0)
    return cmdline_chunks.chunks(prefix, files, slack=LAUNCHER_SLACK)


def per_chunk(prefix, files):
    """One command per chunk of `files`: a tracked-file list on one line passes the Windows limit as the repo grows, and
    the tool cannot start. Both tools read each file alone, so the cut changes no finding."""
    return [prefix + c for c in chunked(prefix, files)]


RUFF_FILES = ("ruff.toml", ".ruff.toml", "pyproject.toml")
# --select on the command line also drops a repo's own ignore list, so each of these is a choice. per-file-ignores is not.
RUFF_CHOICE_KEYS = ("select", "extend-select", "ignore", "extend-ignore")


def no_ruff_table(path):
    """A pyproject.toml whose text never says ruff is no ruff config, so it is not parsed. A file that cannot be read is
    not one of these: the caller reports it."""
    if os.path.basename(path) != "pyproject.toml":
        return False
    try:
        with open(path, "rb") as f:
            return b"ruff" not in f.read()
    except OSError:
        return False


def ruff_choice(root, names):
    """(chose, problem) for the ruff configs among the tracked `names`: chose says which config names its own rules
    ("path names lint.select"), or None; problem names a config that could not be read, which is never "no choice".
    An `extend` target counts as part of the config that extends it, since ruff takes its select from there."""
    todo = [n for n in names if os.path.basename(n) in RUFF_FILES and not no_ruff_table(os.path.join(root, n))]
    if not todo:
        return None, None
    try:
        import tomllib  # novermin  3.11 module; the ImportError branch covers 3.9 (lint/check_python_floor.py)
    except ImportError:
        return None, "ruff could not start: reading %s needs Python 3.11 or newer (tomllib)" % todo[0]
    chose, seen = None, set()
    while todo:
        name = todo.pop(0)
        path = os.path.normpath(os.path.join(root, name))
        if path in seen:
            continue
        seen.add(path)
        try:
            with open(path, "rb") as f:
                table = tomllib.load(f)
            if os.path.basename(path) == "pyproject.toml":
                table = table.get("tool", {}).get("ruff", {})
            for prefix, t in (("", table), ("lint.", table.get("lint", {}))):
                for key in RUFF_CHOICE_KEYS:
                    if key in t:
                        chose = chose or "%s names %s%s" % (name, prefix, key)
            base = table.get("extend")
            if base:
                base = os.path.expandvars(os.path.expanduser(base))
                todo.append(os.path.relpath(os.path.join(os.path.dirname(path), base), root))
        except (OSError, ValueError, AttributeError, TypeError) as e:  # ValueError holds a TOML or UTF-8 error
            return None, "ruff config %s cannot be read: %s" % (name, str(e).replace("\n", " "))
    return chose, None


def run_ruff(ctx):
    files = ctx["found"].get("python", [])
    if not files:
        return None
    chose, problem = ruff_choice(ctx.get("root", "."), ctx["files"])
    if problem:
        ctx["problems"] = [problem]
        return None
    flags = ["check", "--force-exclude"]
    if chose:
        print("code-check: ruff rules: the repo's own, since %s" % chose)
    else:
        select = ",".join(ctx["std"]["languages"]["python"]["lint"]["select"])
        flags += ["--select", select]
        print("code-check: ruff rules: the shared set %s, since no tracked ruff config names %s or %s"
              % (select, ", ".join(RUFF_CHOICE_KEYS[:-1]), RUFF_CHOICE_KEYS[-1]))
    return ("ruff", per_chunk(tool(ctx["std"], "ruff") + flags, files))


def run_mypy(ctx):
    mods = ctx["modules"]
    if not mods:
        return None
    return ("mypy", tool(ctx["std"], "mypy") + ["--strict", "--follow-imports=silent", "--cache-dir=" + os.devnull] + mods)


def run_shellcheck(ctx):
    files = ctx["found"].get("shell", [])
    return ("shellcheck", per_chunk(tool(ctx["std"], "shellcheck-py") + ["--severity=warning"], files)) if files else None


def run_tsc(ctx):
    cmds = []
    for n in ctx["files"]:
        if os.path.basename(n) == "tsconfig.json":
            cmds.append(tool(ctx["std"], "typescript") + ["--noEmit", "-p", n])
    return ("tsc", cmds) if cmds else None


ASTRO_CONFIG = re.compile(r"astro\.config\.(mjs|js|ts|mts|cjs|cts)$")


def run_astro_check(ctx):
    # astro-check, not `astro check`: the latter loads @astrojs/check from the project's node_modules, which CI
    # does not install, and exits 0 at its install prompt. Roots: each tracked astro.config.* folder, plus the
    # common folder of .astro files under no config (a re-check of a project inside it is harmless).
    roots = sorted({os.path.dirname(n) or "." for n in ctx["files"] if ASTRO_CONFIG.match(os.path.basename(n))})
    orphans = [n for n in ctx["found"].get("astro", []) if not any(r == "." or n.startswith(r + "/") for r in roots)]
    if orphans:
        roots.append(os.path.commonpath([os.path.dirname(n) or "." for n in orphans]) or ".")
    cmds = [tool(ctx["std"], "@astrojs/check") + ["--root", r] for r in roots]
    return ("astro-check", cmds) if cmds else None


DIAGNOSTIC = re.compile(r"^(?:(?P<file>.+?)\(\d+,\d+\): )?error TS(?P<code>\d+): (?P<msg>.*)$")
IMPORT_CODES = {"2307", "2305", "2614", "2724"}  # cannot find module; no exported member
# Node 22 rejects an extensionless relative import: TS2834 (no quoted specifier in its text) and TS2835 (has one).
EXTENSION_CODES = {"2834", "2835"}
# "can only be used in TypeScript files": syntax Node cannot parse in a .mjs file (TS8021 and the other JSDoc codes are
# comment syntax to Node, so they are not here).
TS_ONLY_SYNTAX_CODES = {"80%02d" % n for n in range(2, 18)} | {"8037"}
RELATIVE_SPECIFIER = re.compile(r"""['"]\.{1,2}/""")
BUNDLED_SPECIFIER = re.compile(r"""['"]\.{1,2}(?:/|['"])""")  # a bundler also reads `.` and `..` alone as relative
# "this JSX does not parse" outside TS1xxx: an empty `x={}`, more than one root, and a wrong or missing closing tag of
# an element or a fragment.
JSX_PARSE_CODES = {"2657", "17000", "17002", "17008", "17014", "17015"}


UNRESOLVED_CODES = {"2307", "2882"}  # cannot find module, or its types; 2882 is the side-effect import form
SPECIFIER_PATH = re.compile(r"""['"](\.{1,2}/[^'"?#]*)""")


def names_a_file(root, m):
    """True when the unresolved relative specifier of a diagnostic is a file on disk: an asset only a bundler loads."""
    spec = SPECIFIER_PATH.search(m["msg"])
    return bool(spec) and os.path.isfile(os.path.join(root, os.path.dirname(m["file"]), spec[1]))


def mjs_import_problems(lines, stderr="", ext=".mjs", bundled_root=None):
    """The tsc stdout lines that are a problem. Kept in an `ext` file: a broken import of a relative specifier, an
    extensionless relative import, TypeScript-only syntax, and a syntax error (TS1xxx). Dropped: type errors and bare
    or node: modules. checkJs is on for import diagnostics only. A diagnostic with no file (an option or config
    error), a line that is no diagnostic, and no output at all are problems, so a tsc that did not check never reads
    as a pass; stderr text joins the no-output message. bundled_root (the repo root) also drops an unresolved import
    of a file that exists."""
    if not lines:
        return ["tsc exited with an error and printed no diagnostics" + (": " + stderr.strip()[:500] if stderr.strip() else "")]
    kept, keeping = [], False
    relative = BUNDLED_SPECIFIER if ext == ".jsx" else RELATIVE_SPECIFIER
    for line in lines:
        m = DIAGNOSTIC.match(line)
        if m is None:
            if not line.startswith(" "):
                return [line]  # not a diagnostic: a crash or a warning we cannot read
            if keeping:
                kept.append(line)  # the continuation of a kept diagnostic
            continue
        if not m["file"]:
            return [line]
        code = m["code"]
        keeping = m["file"].endswith(ext) and not (
            bundled_root and code in UNRESOLVED_CODES and names_a_file(bundled_root, m)) and (
            (len(code) == 4 and code[0] == "1")  # TS1xxx; TS18048 and the like are type errors
            or (ext == ".jsx" and code in JSX_PARSE_CODES)
            or code in EXTENSION_CODES or code in TS_ONLY_SYNTAX_CODES
            or (code in IMPORT_CODES | UNRESOLVED_CODES and relative.search(m["msg"])))
        if keeping:
            kept.append(line)
    return kept


def mjs_tsconfig(files, root, **overrides):
    """The text of the tsconfig for an import check: the compiler options, and the files to read as `files`, so the list stays
    off the command line (Windows cmd.exe shims cap it near 8191 characters, and tsc reads no response file). It sits in a
    temp folder, so the files are absolute. The default type folders resolve from the tsconfig's own folder, so typeRoots
    names every node_modules/@types from the root up, which is where tsc looks for a cwd at the root."""
    roots, here = [], os.path.abspath(root)
    while True:
        types = os.path.join(here, "node_modules", "@types")
        if os.path.isdir(types):
            roots.append(types.replace(os.sep, "/"))
        parent = os.path.dirname(here)
        if parent == here:
            break
        here = parent
    options = {"noEmit": True, "allowJs": True, "checkJs": True, "module": "nodenext", "moduleResolution": "nodenext",
               "resolveJsonModule": True, "noUncheckedSideEffectImports": True, "skipLibCheck": True, "typeRoots": roots}
    options.update(overrides)
    names = [os.path.join(os.path.abspath(root), n).replace(os.sep, "/") for n in files]
    return json.dumps({"compilerOptions": options, "files": names}, indent=1)


def run_mjs_imports(ctx):
    # nodenext reads .mjs as an ES module, as node does; the files are the tracked .mjs only. The command ends at `-p`:
    # execute writes the tsconfig from the 4th item into its own temp folder, runs there, and removes it. Not the repo
    # root: a file there could be staged, picked up by another tool, or left behind by a killed run. tsc runs with the
    # root as cwd, so the paths it prints are relative to the root.
    files = [n for n in ctx["files"] if n.endswith(".mjs")]
    unread = [n for n in ctx["found"].get("javascript", []) if not n.endswith(".mjs")]
    if unread:
        print("code-check: javascript typecheck: skipped for %d .js, .cjs or node script files, mjs-imports reads .mjs only" % len(unread))
    cmd = tool(ctx["std"], "typescript") + ["--pretty", "false", "-p"]
    return ("mjs-imports", cmd, mjs_import_problems, lambda root: mjs_tsconfig(files, root)) if files else None


def run_jsx_imports(ctx):
    # A .jsx file is built by a bundler, not run by node, so it resolves as a bundler does and needs no extension.
    files = ctx["found"].get("jsx", [])

    def keep(lines, stderr):
        return mjs_import_problems(lines, stderr, ".jsx", ctx["root"])

    def project(root):
        return mjs_tsconfig(files, root, jsx="preserve", target="esnext", module="esnext", moduleResolution="bundler")

    cmd = tool(ctx["std"], "typescript") + ["--pretty", "false", "-p"]
    return ("jsx-imports", cmd, keep, project) if files else None


RUNNERS = {"ruff": run_ruff, "mypy": run_mypy, "shellcheck": run_shellcheck, "tsc": run_tsc, "astro-check": run_astro_check,
           "mjs-imports": run_mjs_imports, "jsx-imports": run_jsx_imports}


def execute(name, cmd, root, keep=None, project=None):
    """Runs each command; a nonzero exit is a problem. keep (lines -> the lines that are problems) narrows the
    stdout of a tool whose other findings are out of scope (it also gets stderr, for its no-output message); with
    keep, an exit with no kept line passes. A tool that exits nonzero with nothing on stdout is asked `--version`: one
    that cannot answer never started (pipx or npx with no route to the index), so it reads `could not start`, which
    ci-job reads as unknown; one that answers started, and its failure, stderr alone included, is a problem. A tool
    that printed diagnostics on stdout started, so it is not asked. project (root -> tsconfig text) is written to a fresh temp
    folder for the run, and its path ends each command."""
    cmds = cmd if cmd and isinstance(cmd[0], list) else [cmd]
    if not project:
        return run_commands(name, cmds, root, keep)
    with tempfile.TemporaryDirectory(prefix="code-check-") as folder:
        config = os.path.join(folder, "tsconfig.json")
        with open(config, "w", encoding="utf-8") as f:
            f.write(project(root))
        return run_commands(name, [c + [config] for c in cmds], root, keep)


# How to get a launcher that is not on PATH: the line a lane reads when a ready check reads unknown for it.
INSTALL_HINTS = {
    "pipx": " (install pipx: `brew install pipx`, or `python3 -m pip install --user pipx`)",
    "npx": " (install Node.js, which brings npx)",
}


def run_commands(name, cmds, root, keep):
    for c in cmds:
        try:
            p = sh(c, root)
            if p.returncode and not p.stdout.strip() and isinstance(c, Command):
                probe = sh(list(c[:c.launcher]) + ["--version"], root)
                if probe.returncode:
                    said = [x.strip() for x in (probe.stderr + probe.stdout).splitlines() if x.strip()]
                    return ["%s could not start: %s" % (name, said[0][:300] if said else "--version exited %d" % probe.returncode)]
        except FileNotFoundError as e:
            # Windows words it "[WinError 2] The system cannot find the file specified", with no program; POSIX already names it
            program, text = str(e.filename or c[0]), str(e)
            said = text if program in text else "%s: %s" % (text, program)
            return ["%s could not start: %s%s" % (name, said, INSTALL_HINTS.get(os.path.basename(program), ""))]
        if p.returncode:
            # keep reads stdout only: stderr holds tool chatter such as npm's update notice, not diagnostics
            lines = (p.stdout if keep else p.stdout + p.stderr).strip().splitlines()
            if keep:
                lines = keep(lines, p.stderr)
                if not lines:
                    continue
            return ["%s found problems (exit %d):" % (name, p.returncode)] + lines[:40]
    return []


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--base", default="")
    ap.add_argument("--main", default="", help="the current default branch; the shrink check runs against it too")
    ap.add_argument("--list-lines", action="store_true",
                    help="also run lint/check_list_lines.py (decision lists-one-line-per-item) on the lists the change adds an item to; off by default")
    ap.add_argument("--pins", action="store_true", help="print the pip specs of the tools the tests install, then exit")
    args = ap.parse_args(argv)
    if args.pins:
        tools = load_standard()["tools"]
        print(" ".join("%s==%s" % (k, tools[k]) for k in ("ruff", "mypy", "shellcheck-py")))
        return 0
    root = os.path.abspath(args.root)
    std = load_standard()
    failures = table_problems(std, RUNNERS)
    cfg_path = os.path.join(root, CONFIG)
    cfg = json.load(open(cfg_path, encoding="utf-8")) if os.path.exists(cfg_path) else {}
    modules = cfg.get("mypy_modules", [])
    for e in cfg.get("exclude", []):
        if not e.strip().strip("/"):
            failures.append("empty exclude entry %r in %s matches every file" % (e, CONFIG))
    files, problem = tracked(root, [e for e in cfg.get("exclude", []) if e.strip().strip("/")])
    if problem:
        return report(failures + [problem])
    found, missing = classify(root, files, std)
    for n in missing:
        failures.append("%s: language has no row in lint/code_check_standard.json; add a row or list the path in %s exclude" % (n, CONFIG))
    event = os.environ.get("GITHUB_EVENT_NAME")
    if os.environ.get("CI") and event in BASE_EVENTS and args.base in ("", ZERO):
        failures.append("code-check: base unknown: a %s run has a base commit, and this call passed none. To clear it: "
                        "under this step's with:, set base: %s" % (event, BASE_VALUE))
    refs = [(args.base, "base")]
    main_commit = commit(root, args.main)
    if main_commit is None or main_commit != commit(root, args.base):
        refs.append((args.main, "main"))
    for ref, label in refs:
        try:
            if label == "main":
                old, ref = main_config(root, ref)
            else:
                old = base_config(root, ref, label)
            moved = renames(root, ref) if old is not None else {}
        except Unread as e:
            failures.append(str(e))
            continue
        # Both refs often report the same loss; print it once.
        failures += [f for f in list_problems(old, cfg, files, moved) if f not in failures]
    for m in modules:
        if m not in files:
            failures.append("mypy list names %s, which is not a tracked file; remove it from mypy_modules, or list its new path" % m)
    if "python" not in found and modules:
        failures.append("mypy list is set but the repo tracks no Python")
    ctx = {"std": std, "root": root, "files": files, "found": found, "modules": [m for m in modules if m in files]}
    for lang in sorted(found):
        row = std["languages"][lang]
        for layer in std["layers"]:
            cell = row[layer]
            if "skip" in cell:
                print("code-check: %s %s: skipped, %s" % (lang, layer, cell["skip"]))
                continue
            plan = RUNNERS[cell["run"]](ctx)
            problems = ctx.pop("problems", [])
            if problems:
                print("code-check: %s %s: %s FAIL" % (lang, layer, cell["run"]))
                failures += problems
                continue
            if plan is None:
                print("code-check: %s %s: nothing to run for %s" % (lang, layer, cell["run"]))
                continue
            problems = execute(plan[0], plan[1], root, *plan[2:])
            print("code-check: %s %s: %s %s" % (lang, layer, plan[0], "FAIL" if problems else "pass"))
            failures += problems
    failures += comment_check(root, args.base, cfg.get("exclude", []))
    if args.list_lines:
        failures += list_lines_check(root, args.base, cfg.get("exclude", []))
    if cfg.get(SCOPE_KEY):
        failures += scope_before_subject_check(root, args.base, cfg.get("exclude", []))
    return report(failures)


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "hooks"))
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv[1:]))
