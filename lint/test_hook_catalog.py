#!/usr/bin/env python3
"""Cases for lint/hook_catalog.py: the generated page of hooks, prompt judges, mods and skills.

Run: python3 lint/test_hook_catalog.py -v

One readable page says, for each hook, judge and mod, what it does and which model and effort
it runs on. The page is generated, never kept by hand. Skills are in scope too. Their source is
the frontmatter description.

Interface the generator must meet.
- lint/hook_catalog.py, stdlib only, Python 3.11. Root: the repo root, or env HOOK_CATALOG_ROOT
  (same layout). Every fixture case sets HOOK_CATALOG_ROOT to a temp tree.
- No argument: write docs/catalog.md. `--print`: write the render to stdout, exit 1 while a problem
  stands (the problems go to stderr), else exit 0. stdout is UTF-8 whatever the console codepage.
- `--check`: exit 0 and print nothing when docs/catalog.md equals the render (CRLF normalized).
  Exit 1: one line per problem, naming the offender (stale page, empty source, missing row).
  Exit 2: the path of an input it cannot read (settings.json, the model table, a file it names).
- A description cell (What it does) longer than CELL_CAP characters is cut to at most CELL_CAP
  characters and ends in an ellipsis (U+2026). CELL_CAP is a named constant in lint/hook_catalog.py.
  A cut never splits a backtick span, and every row keeps its cells.
- Sources, read from the root:
  - settings.json `hooks`: one row per registration (event, matcher, `if`, command or prompt).
  - A command names its script as `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/<path>`. Source: a .py
    docstring (ast.get_docstring), or a .sh leading comment block after an optional shebang, which
    stops at the first other line. No docstring is a problem.
  - A command that names no script is inline. Its text is the one-line value in
    lint/hook_catalog_inline.json under its sidecar key: its label (the event, then ` matcher=<m>` and
    ` if=<c>` when present), then ` #` and the first 8 hex digits of the SHA-256 of the command text
    (a changed command changes its key, so it fails --check until its summary is keyed).
    Its row key is `inline: <label>`. A key with no value, an empty or multi-line value, a key
    written twice, or a sidecar key that matches no inline command is a problem. A missing sidecar is a problem
    too: exit 1, never exit 2.
  - A prompt's first sentence: text up to and including the first ". ", or up to the first
    newline, whichever comes first. An empty first sentence is a problem.
  - Enabled mods: `enabledPlugins` keys `<name>@claude-settings` set true. Source: the text
    under the first heading of mods/<name>/README.md, up to the next heading. No README, or
    empty text, is a problem.
  - Skills: skills/<name>/SKILL.md, frontmatter `description` (plain, quoted, or `>` folded).
    Missing or empty is a problem.
  - Model and effort: the model-table row whose first cell names the script in backticks. If that
    first cell also names an event (a bare settings.json event word after the path, as in
    "UserPromptSubmit only"), the row goes to that event's registration alone, and the script's other
    registrations take "no model". A row that names no event goes to every registration of the script.
    None: "no model" and "n/a". A prompt hook takes its own `model` field, effort "n/a". A skill takes
    "no model". A script that calls or defines invoke_model (ast) needs its own table row.
    An inline command takes "no model" and "n/a".
- Page: docs/catalog.md. Header row, exactly:
  | Key | Kind | Event | Matcher | If | Model | Effort | What it does |
  Kind: hook, judge, mod or skill. Key: the script path (hook), the first sentence (judge),
  mods/<name> (mod), skills/<name> (skill). A pipe inside a cell is written \\|.
  Event, Matcher and If are "-" when absent. Mods and skills have no event, matcher or if.

Real-repo cases R1-R9 read this repo.
Fixture cases F1-F29 run the generator on temp trees, so a generator that is silent for every
input fails them. F25 and F28 pin the Modes and duplicate-key checks, F26 and F27 pin
the hash-keyed sidecar, and F29 pins the orphan check.
Unit cases U1-U4 pin the table and sentence helpers used here.

Scanner rule: Python docstrings go through ast. The .sh header reader and the frontmatter reader
are hand scanners; they get the comment-opener, lone-quote and multi-line-string cases (F2-F6,
F11-F16). JavaScript is not scanned, so the multi-line template-literal case does not apply.

Records page: a live index for this and all repos. It deletes stale rulings and rewrites in place,
and never stores an overruled history. Cases A, B, C, D and R10-R13 pin it; U5-U7 pin the readers
they use. Interface the generator must meet. One home: the same generator, no second script.
- No argument writes every page it owns: docs/catalog.md and docs/records.md. `--check` checks both:
  a missing or stale page, or a problem, is exit 1 and names the page or the offender. `--print`
  stays the catalog page only (R7). F18, F19, F26 and F27 publish with a no-argument run.
- Merge-time rebuild. The shared merge tool (merge/merge.py,
  cases in merge/test_merge.py, class RecordsRebuild) rewrites the records page on the pull request
  head before it merges, the way it claims record numbers. So a pull request need not carry a fresh
  page. `--check` is mode-aware, as the stamp engine's check is (onDefaultBranch): on a waived run, a
  pull request run (GITHUB_BASE_REF set, or GITHUB_REF under refs/pull/) or a dispatched run of a branch
  other than main (GITHUB_EVENT_NAME workflow_dispatch, GITHUB_REF refs/heads/<lane>), a stale or missing
  docs/records.md is no failure and prints nothing. On any other run (a push to the default branch, a
  dispatch of main, a laptop) it fails and names the page. A problem (a history marker, an empty record,
  an unreadable file) and the catalog page stay red everywhere. Why keep the check: after a merge made
  without the tool, or a failed rebuild, main would hold a stale index and no signal. The push check on
  main is that signal, and the next merge heals it. Why lenient on a waived run: each pull request that
  touches a record would have to carry a regenerated page, and two of them conflict on it. A lane cannot
  commit the page either, so its dispatched run would be red for a page only the merge writes. R10-R13
  read the committed page, so they are skipped on a waived run (pull_request_run). The fixture cases drop
  the runner's run variables (B6-B16 and U8 set them).
- A root with no records at all (no record folder, no rule marker) writes no page: exit 0, nothing
  written, `--check` silent. The merge tool runs the generator on every repo it merges (D5).
- `--root DIR` is the repo root, the same as the environment variable HOOK_CATALOG_ROOT (both work).
  It never comes from the working folder.
- Catalog parts: a hooks/, skills/ or mods/ folder. A root with none writes and checks only
  docs/records.md and never reads settings.json or the model table. A root with a part and no
  settings.json is still exit 2 (F20).
- Records, read from the root: the `<!-- rule:<id> -->` markers in CLAUDE.md, and the .md files in
  decisions/, debts/ and plans/. A README.md in a folder is no record. Other files and a
  missing folder are ignored. A file the generator cannot read is exit 2 naming it. An empty record,
  or a debt with no What, is a problem: exit 1 naming the file.
- Page: one `## ` section per kind, in this order, only when it has a row: Mandates, Rulings, Build
  designs, Unsorted decisions, Debts, Plans. Each holds a table headed Slug | Gist | Link.
  Slug: the rule id, or the file name without .md. Link: `../CLAUDE.md` or `../<folder>/<slug>.md`.
  Rows: Mandates in CLAUDE.md order, every other kind sorted by slug. A pipe in a gist is written \\|.
- Rulings: Kind: process. Build designs: Kind: build. Unsorted decisions: no Kind line, or a Kind
  the generator does not know (that may instead be a problem naming the file). A Kind line counts
  outside fenced text only: a fenced example of both kinds counts for neither (the FENCED_KINDS fixture).
- Gist, one sentence, text flattened first (lines wrap). A sentence ends at ". ", "? " or "! ", or at
  the end of its block. Mandate: the first sentence of the rule's text, which runs from the paragraph
  start (a bold lead label dropped) or the marker before it, to its marker. Decision: the first block
  under the first `## Ruling` or `## The ruling`, else under `## The question`, else the first
  paragraph under the H1, else the H1 text. A list item is a block; its marker is dropped. Other
  text stays as written, so a decision whose paragraph opens with bold text (the real
  one-shared-record-stamp does) keeps it. Debt: the What. Plan: the first line, its
  leading # dropped. Frontmatter (A17-A24): a record that opens with `---` on line 1, key lines and a
  closing `---` gives its `title:` as the gist, quotes dropped, when it has no ruling, question or
  H1 to read. A title reads as a skill's `description` does: an escaped or doubled quote, a trailing
  comment and a `>` block scalar. Frontmatter with no title gives way to the H1. A `---` block below
  line 1 is prose, and so is a block that never closes.
  Not pinned: a title against a ruling, a question or an H1 in the same record.
- No overruled history. A marker is Superseded, Overruled, Previously, "was:", "no longer in force"
  or "Old ruling", in any case. The other five fail only where they open a block: the text of a
  heading, a paragraph, or a list item, after an optional list marker and emphasis marks around the
  marker itself. "was:" fails where it opens a block, or where the word "old" comes earlier in the
  same block ("the old wording was: ..."). A bare "no longer" is no marker. The failure is one line per
  offender, `<path>:<line>`, 1-based, forward slashes. CLAUDE.md, decisions/, debts/ and
  plans/ are read; a README.md is not. Fenced blocks and inline code are code, not read. HTML
  comments are not special: their lines are read as prose, so history hidden in a comment fails when
  it opens a block. A continuation line of a wrapped paragraph does not open a block.
  Why the marker must open a block: the plain rule "the marker appears anywhere in the prose" would
  fire on behaviour prose ("the guard no longer crashes"), CI runs ("cancels superseded runs"), and
  a rule quoted by name. That would cry wolf. The cost: kept history that says "(superseded by
  the floor, kept as evidence)" mid-sentence is not caught. A debt's What describing a gap may say
  "no longer", and it opens with its "**What.**" label.
- Scanner cases (rule building-scanner-respects-strings), the markdown form. A comment opener, a
  quote or a backtick inside code or a fence must not hide, or invent, a marker, a heading, a Kind
  line or a rule marker. A multi-line fenced block is the multi-line-template-literal case. A lone
  quote or backtick in text must not open a string.
"""
import ast
import builtins
import collections
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GEN = os.path.join(HERE, "hook_catalog.py")
INLINE_JSON = os.path.join(HERE, "hook_catalog_inline.json")
PAGE = "docs/catalog.md"  # the generated catalog page, relative to the root: real_page reads it from the generator's output folder
TABLE = os.path.join(ROOT, "docs", "decisions", "agent-model-cap.md")
COLUMNS = ["Key", "Kind", "Event", "Matcher", "If", "Model", "Effort", "What it does"]
CMD_PATH = re.compile(r"\$\{CLAUDE_CONFIG_DIR:-\$HOME/\.claude\}/([\w./-]+\.(?:py|sh|mjs|js))")
TABLE_PATH = re.compile(r"`([\w./-]+\.(?:py|sh|mjs|js))`")
LABEL = re.compile(r"^(\S+)(?: matcher=(\S+))?(?: if=(.+))?$")

sys.path.insert(0, HERE)
from test_settings_matcher import SETTINGS, JUDGE_TYPES, judge_hooks  # noqa: E402  one home for settings.json, the judge walk and its hook types
from check_skill_model_rows import skill_names  # noqa: E402  one home for "a skill is a folder with SKILL.md"
from hook_catalog import pull_request_run  # noqa: E402  one home for the records waiver: the generator's own rule for a waived run
import hook_catalog  # noqa: E402  the generator; render_concept is looked up by name (ConceptPage.render)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per test run (lint/_test_temp.py)

RUN_DIR = _test_temp.run_folder()  # the fixture trees of Tree below live in this run folder, never in the system temp dir


def read(path, encoding="utf-8-sig"):
    with open(path, encoding=encoding) as handle:
        return handle.read()


def registrations():
    """(event, matcher, if, hook) for each settings.json hook. An absent matcher or if is '-'."""
    for event, entries in json.loads(read(SETTINGS))["hooks"].items():
        for entry in entries:
            for hook in entry.get("hooks", []):
                yield event, entry.get("matcher", "-"), hook.get("if", "-"), hook


def command_script(hook):
    found = CMD_PATH.search(hook.get("command", ""))
    return found.group(1) if found else None


def inline_label(event, matcher, cond):
    """The label of an inline command: its row is "inline: <label>", and its sidecar key adds the hash (sidecar_key)."""
    return event + ("" if matcher == "-" else " matcher=" + matcher) + ("" if cond == "-" else " if=" + cond)


def sidecar_key(label, command):
    """The sidecar key of an inline command: its label, " #", then the first 8 hex digits
    of the SHA-256 of its command text. Written here from the spec, not imported from the generator."""
    return "%s #%s" % (label, hashlib.sha256(command.encode("utf-8")).hexdigest()[:8])


def first_sentence(prompt):
    """Text up to and including the first '. ', or up to the first newline, whichever is first."""
    text = prompt.strip()
    cuts = [i for i in (text.find("\n"), text.find(". ")) if i != -1]
    end = min(cuts) if cuts else len(text)
    if end < len(text) and text[end] == ".":
        end += 1
    return text[:end].strip()


def split_cells(line):
    """Cells of one markdown table line. An escaped pipe (\\|) stays inside its cell."""
    text = line.strip()
    body = text[1:-1] if text.endswith("|") else text[1:]
    return [cell.replace("\\|", "|").strip() for cell in re.split(r"(?<!\\)\|", body)]


def page_rows(text):
    """Data rows of every table whose header is COLUMNS, each a dict keyed by column name."""
    rows, state = [], None
    for line in text.replace("\r\n", "\n").split("\n"):
        if not line.lstrip().startswith("|"):
            state = None
            continue
        cells = split_cells(line)
        if state is None:
            if cells == COLUMNS:
                state = "separator"
            continue
        if state == "separator":
            state = "body"
            continue
        rows.append(dict(zip(COLUMNS, cells + [""] * len(COLUMNS))))
    return rows


def table_rows():
    """{(script path, event): (model token, effort token)} for each model-table row that names a script.
    The event is each settings.json event word in the first cell, else "" for a row that names none.
    Written here from the spec, not imported from the generator."""
    events = sorted(json.loads(read(SETTINGS))["hooks"])
    found = {}
    for line in read(TABLE).replace("\r\n", "\n").split("\n"):
        if not line.lstrip().startswith("|"):
            continue
        cells = split_cells(line)
        path = TABLE_PATH.search(cells[0]) if cells else None
        if not path or len(cells) < 3:
            continue
        model = re.match(r"[\w.-]+", cells[1])
        value = (model.group(0) if model else "", cells[2].strip("` "))
        for event in [e for e in events if re.search(r"\b%s\b" % e, cells[0])] or [""]:
            found[(path.group(1), event)] = value
    return found


def invoke_model_callers():
    """Registered Python scripts that call or define invoke_model. Found with ast."""
    found = set()
    for _event, _matcher, _cond, hook in registrations():
        path = command_script(hook) if hook.get("type") == "command" else None
        if not path or not path.endswith(".py"):
            continue
        for node in ast.walk(ast.parse(read(os.path.join(ROOT, path)))):
            if isinstance(node, ast.FunctionDef) and node.name == "invoke_model":
                found.add(path)
            if isinstance(node, ast.Call):
                func = node.func
                name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
                if name == "invoke_model":
                    found.add(path)
    return found


def model_matches(cell, want):
    """The Model cell is the model, optionally followed by a clause: 'haiku' or 'haiku, through ...'."""
    return cell == want or re.match(re.escape(want) + r"[ ,(]", cell) is not None


RUN_ENV = ("GITHUB_BASE_REF", "GITHUB_REF", "GITHUB_REF_NAME", "GITHUB_EVENT_NAME")  # what Actions sets on a pull request or a dispatched run


def generator(root, *args, cwd=None, flag_root=False, env=None):
    """Run lint/hook_catalog.py on root (None: the real repo). Returns (code, stdout, stderr).
    The root goes in the environment variable, or as --root DIR with flag_root. cwd: the working folder, root by default.
    env: variables to add. A fixture run (root given) drops the runner's run variables first, so a fixture
    behaves the same on a laptop and in a CI run; the real repo (root None) keeps them."""
    if not os.path.exists(GEN):
        raise AssertionError("lint/hook_catalog.py does not exist yet: the builder writes it")
    child = dict(os.environ)
    child.pop("HOOK_CATALOG_ROOT", None)
    if root is not None:
        for name in (*RUN_ENV, *hook_catalog.ruled_store.STRIPPED):  # git's location variables too: a fixture's fetch must not reach an outer repo
            child.pop(name, None)
    child.update(env or {})
    env = child
    argv = [sys.executable, GEN, *args]
    if root is not None:
        if flag_root:
            argv += ["--root", root]
        else:
            env["HOOK_CATALOG_ROOT"] = root
    proc = subprocess.run(argv, cwd=cwd or root or ROOT, env=env,
                          capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=120)
    return proc.returncode, proc.stdout, proc.stderr


_REAL_PAGES = {}  # the folder that lint/hook_catalog.py --out wrote the real repo's generated pages to, filled once per run


def real_page(rel):
    """Path of the real repo's generated page `rel` (PAGE or RECORDS_PAGE). The pages are not tracked (ruling 111c, Dec 4,
    2026; "exactly yes, please fix it", 15:13 CST Dec 12, 2026), so each Real case reads what the generator writes now,
    under this run's folder, and never a committed copy. A failed write fails the case with the generator's output."""
    if "dir" not in _REAL_PAGES:
        out = os.path.join(RUN_DIR, "real-pages")
        code, stdout, stderr = generator(None, "--out", out)
        if code != 0:
            raise AssertionError("lint/hook_catalog.py --out failed (%d): %s%s" % (code, stdout, stderr))
        _REAL_PAGES["dir"] = out
    return os.path.join(_REAL_PAGES["dir"], *rel.split("/"))


def fixture_git(root, *args):
    """One git start in the fixture repo `root`, without the variables ruled_store strips, so an outer repo never answers.
    Returns its stdout, stripped."""
    env = {key: value for key, value in os.environ.items() if key not in hook_catalog.ruled_store.STRIPPED}
    done = subprocess.run(["git", "-C", root, "-c", "commit.gpgsign=false", "-c", "user.name=fixture",
                           "-c", "user.email=fixture@example.invalid", *args],
                          check=True, env=env, capture_output=True, text=True, timeout=60)
    return done.stdout.strip()


# Text markers the SessionStart refresh must keep: the remote exit, the fast-forward-only move of
# main, and the pin helper it runs. It must not contain stash, reset, switch, checkout or --force.
# It must not force a refspec into a local branch: a forced update of remote-tracking refs loses no
# local work, a forced update into refs/heads/ can. Behaviour is pinned by the cases in
# merge/test_install_from_main.sh; no case runs those words, so this text lint is the only guard on them.
SESSION_REFRESH_MUST = (
    '[ -n "$CLAUDE_CODE_REMOTE" ] && exit 0',
    'refs/remotes/origin/main:refs/heads/main',
    'merge -q --ff-only origin/main',
    'merge/install_from_main.sh',
)
SESSION_REFRESH_MUST_NOT = ("stash", "reset", "switch", "checkout", "--force")
# A `+` refspec whose destination is a local branch: `:refs/heads/<name>`, or a short name outside refs/, which git
# fetch reads as refs/heads/<name> (`+main:main`). A destination under refs/remotes/, or remotes/, which git reads the
# same, is not matched. A glob or a template (`*`, `${b}`) is part of a name. The character classes stop at a space,
# quote, `;` or `:`, so the one refspec is matched on its own.
FORCED_LOCAL_REFSPEC = re.compile(r"\+[A-Za-z][\w./$*{}-]*:(?:refs/heads/|(?!refs/|remotes/))[A-Za-z$*{}][\w./$*{}-]*")


# ---- real repo -------------------------------------------------------------------------------


class RealRepo(unittest.TestCase):
    def page(self):
        path = real_page(PAGE)
        if not os.path.exists(path):
            self.fail("lint/hook_catalog.py --out wrote no %s" % PAGE)
        return read(path)

    def test_r3_every_enabled_repo_mod_has_a_row(self):
        plugins = json.loads(read(SETTINGS)).get("enabledPlugins", {})
        mods = sorted(k.split("@")[0] for k, on in plugins.items()
                      if on is True and k.endswith("@claude-settings"))
        self.assertTrue(mods, "no enabled @claude-settings mod, so the scan proves nothing")
        keys = {r["Key"].strip("`") for r in page_rows(self.page()) if r["Kind"] == "mod"}
        missing = ["mods/" + m for m in mods if "mods/" + m not in keys]
        self.assertFalse(missing, "no mod row for: " + ", ".join(missing))

    def test_r4_every_skill_folder_has_a_row_that_says_no_model(self):
        names = skill_names()
        self.assertTrue(names, "no skill folder, so the scan proves nothing")
        by_key = {r["Key"].strip("`"): r for r in page_rows(self.page()) if r["Kind"] == "skill"}
        problems = []
        for name in names:
            row = by_key.get("skills/" + name)
            if row is None:
                problems.append("no skill row for skills/%s" % name)
            elif row["Model"] != "no model":
                problems.append("skills/%s: Model %r, want 'no model'" % (name, row["Model"]))
        self.assertFalse(problems, "\n".join(problems))

    def test_r5_one_row_per_registration_and_no_stale_hook_row(self):
        want = collections.Counter()
        for event, matcher, cond, hook in registrations():
            if hook.get("type") == "command":
                key = command_script(hook) or "inline: " + inline_label(event, matcher, cond)
                want[(key, event, matcher, cond)] += 1
            elif hook.get("type") in JUDGE_TYPES:
                want[(first_sentence(hook.get("prompt", "")), event, matcher, cond)] += 1
        self.assertTrue(want, "no registration found, so the scan proves nothing")
        got = collections.Counter(
            (r["Key"].strip("`"), r["Event"], r["Matcher"], r["If"])
            for r in page_rows(self.page()) if r["Kind"] in ("hook", "judge"))
        missing, extra = want - got, got - want
        problems = ["missing row: %r" % (k,) for k in missing] + ["stale row: %r" % (k,) for k in extra]
        self.assertFalse(problems, "\n".join(problems))
        # Each judge hook (prompt or agent) has a judge row keyed by its first sentence.
        # Named failure: a judge row that lost its key, so the page hides which judge runs.
        judge_page = page_rows(self.page())
        problems, seen = [], 0
        for label, hook in judge_hooks():
            seen += 1
            found = LABEL.match(label)
            event, matcher, cond = found.group(1), found.group(2) or "-", found.group(3) or "-"
            key = first_sentence(hook.get("prompt", ""))
            if not key:
                problems.append("%s: prompt has no first sentence" % label)
            elif not any(r["Kind"] == "judge" and r["Key"].strip("`") == key
                         and (r["Event"], r["Matcher"], r["If"]) == (event, matcher, cond) for r in judge_page):
                problems.append("%s: no judge row keyed by %r" % (label, key))
        # settings.json registers no prompt or agent hook now: every judge is a command hook, so no
        # override is out of reach. The scan finds none, and the page holds no judge row.
        self.assertEqual(seen, 0, "a prompt or agent hook is registered again: an owner override cannot lift it")
        self.assertEqual([r["Key"] for r in judge_page if r["Kind"] == "judge"], [], "stale judge row")
        self.assertFalse(problems, "\n".join(problems))

    def test_r1b_every_inline_command_has_one_line_summary_in_the_sidecar(self):
        inline = [(inline_label(event, matcher, cond), hook.get("command", ""))
                  for event, matcher, cond, hook in registrations()
                  if hook.get("type") == "command" and command_script(hook) is None]
        self.assertTrue(inline, "no inline command in settings.json, so the scan proves nothing: "
                                "the SessionStart startup|resume refresh must stay inline (F1 ruling)")
        self.assertTrue(os.path.isfile(INLINE_JSON), "lint/hook_catalog_inline.json does not exist")
        summaries = json.loads(read(INLINE_JSON))
        rows = {r["Key"].strip("`"): r for r in page_rows(self.page()) if r["Kind"] == "hook"}
        problems, keys = [], set()
        for label, command in inline:
            key = sidecar_key(label, command)
            keys.add(key)
            text = summaries.get(key)
            if not isinstance(text, str) or not text.strip():
                problems.append("%s: no summary under the key %r in lint/hook_catalog_inline.json" % (label, key))
                continue
            if "\n" in text or text != text.strip():
                problems.append("%s: summary is not one trimmed line" % label)
            row = rows.get("inline: " + label)
            if row is None:
                problems.append("%s: no row keyed 'inline: %s'" % (label, label))
            elif row["What it does"] != " ".join(text.split()):
                problems.append("%s: row text %r is not the summary %r" % (label, row["What it does"], text))
        for stray in sorted(set(summaries) - keys):
            problems.append("%s: sidecar key matches no inline command" % stray)
        self.assertFalse(problems, "\n".join(problems))

    def test_r5b_every_hook_judge_mod_and_skill_row_is_filled_in(self):
        problems = []
        for r in page_rows(self.page()):
            name = r["Key"] or "(no key)"
            if r["Kind"] in ("hook", "judge"):
                if r["Event"] in ("", "-"):
                    problems.append("%s: no event" % name)
                if not r["Matcher"]:
                    problems.append("%s: matcher cell empty (write - when absent)" % name)
            for col in ("Model", "Effort", "What it does"):
                if not r[col]:
                    problems.append("%s: %s is empty" % (name, col))
        self.assertFalse(problems, "\n".join(problems))

    def test_r6_model_and_effort_match_settings_and_the_model_table(self):
        rows = {}
        for r in page_rows(self.page()):
            if r["Kind"] in ("hook", "judge"):
                rows[(r["Key"].strip("`"), r["Event"], r["Matcher"], r["If"])] = r
        table = table_rows()
        problems = []
        for event, matcher, cond, hook in registrations():
            if hook.get("type") == "command":
                path = command_script(hook)
                key = (path or "inline: " + inline_label(event, matcher, cond), event, matcher, cond)
                want_model, want_effort = table.get((path, event), table.get((path, ""), ("no model", "n/a")))
            elif hook.get("type") == "prompt":
                key = (first_sentence(hook.get("prompt", "")), event, matcher, cond)
                want_model, want_effort = hook.get("model", ""), "n/a"
            else:
                continue
            row = rows.get(key)
            if row is None:
                continue  # R5 names the missing row
            if not model_matches(row["Model"], want_model):
                problems.append("%r: Model %r, want %r" % (key, row["Model"], want_model))
            if row["Effort"] != want_effort:
                problems.append("%r: Effort %r, want %r" % (key, row["Effort"], want_effort))
        for path in sorted(invoke_model_callers() - {p for p, _event in table}):
            problems.append("%s calls invoke_model but has no model-table row" % path)
        self.assertFalse(problems, "\n".join(problems))

    def test_r8_header_says_a_row_that_names_an_event_gives_its_model_to_that_event_only(self):
        # A text lint on the page header. The page is all a reader sees of the rule, so it must say it.
        head = [p for p in self.page().split("\n\n") if p.startswith("Model and effort come from the model table")]
        self.assertTrue(head, "the page header has no 'Model and effort come from the model table' paragraph")
        self.assertIn("event", head[0], "the header does not say that a model-table row naming an event gives its model to that event only")

    def test_r9_session_start_refresh_has_its_text_markers(self):
        # A text lint, not a behaviour test. The refresh stays inline: a move into a script checks
        # recovery on an install.
        commands = [hook.get("command", "") for event, matcher, _cond, hook in registrations()
                    if event == "SessionStart" and matcher == "startup|resume" and hook.get("type") == "command"]
        refresh = [c for c in commands if "CLAUDE.md" in c]
        self.assertEqual(len(refresh), 1, "want one SessionStart startup|resume refresh that reads CLAUDE.md, found %d" % len(refresh))
        missing = [m for m in SESSION_REFRESH_MUST if m not in refresh[0]]
        found = [m for m in SESSION_REFRESH_MUST_NOT if m in refresh[0]]
        found += FORCED_LOCAL_REFSPEC.findall(refresh[0])
        self.assertFalse(missing, "the SessionStart refresh lost: %s" % ", ".join(missing))
        self.assertFalse(found, "the SessionStart refresh now has: %s" % ", ".join(found))


# ---- fixtures: the generator on temp trees ----------------------------------------------------

TABLE_TEXT = """# Model table

| Point | Model | Effort |
|---|---|---|
| every other hook and guard | no model; plain code | n/a |
| skill `alpha` | no model pin; runs on the caller's model | none |
| judge (`hooks/ok_judge.py`) | haiku, through `decision_watch.invoke_model` | xhigh |
"""


def command(path):
    return {"type": "command",
            "command": 'g="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/%s"; [ -f "$g" ] || exit 0; exec python3 "$g"' % path}


def judge(prompt="Judge this AskUserQuestion call: $ARGUMENTS\nAnswer ok.", model="claude-sonnet-5-5"):
    return {"type": "prompt", "model": model, "prompt": prompt}


def skill_md(frontmatter, body="Body text.\n"):
    return "---\nname: alpha\n%s\n---\n\n%s" % (frontmatter, body)


def files(hooks=None, plugins=None, extra=None):
    out = {
        "settings.json": json.dumps({"hooks": hooks or {}, "enabledPlugins": plugins or {}}),
        "decisions/agent-model-cap.md": TABLE_TEXT,
        "skills/alpha/SKILL.md": skill_md("description: Use when testing alpha."),
    }
    out.update(extra or {})
    return out


CLEAN_HOOKS = {
    "Stop": [{"hooks": [command("hooks/ok.py"), command("hooks/ok_judge.py")]}],
    "PreToolUse": [{"matcher": "AskUserQuestion", "hooks": [judge()]}],
}


def clean():
    return files(hooks=CLEAN_HOOKS, plugins={"tw@claude-settings": True}, extra={
        "hooks/ok.py": '"""Does one thing, plainly."""\nprint("ok")\n',
        "hooks/ok_judge.py": '"""Judges one thing."""\nfrom decision_watch import invoke_model\ninvoke_model("x")\n',
        "mods/tw/.claude-plugin/plugin.json": "{}\n",
        "mods/tw/README.md": "# tw\n\nA mod that does one thing.\n",
    })


def put(root, rel, text):
    path = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def row_for(rows, key):
    for r in rows:
        if r["Key"].strip("`") == key:
            return r
    raise AssertionError("no row keyed %s in the page" % key)


# One script registered under three events, as local_time is. Its docstring has a Modes line per event.
CLOCK_DOC = ('"""Tells the session the time, and gives an agent the time.\n\nModes:\n'
             '- UserPromptSubmit: Tells the session the time.\n'
             '- SubagentStart: Gives the agent the time.\n'
             '- PostToolUse: Notes the time after one read.\n"""\nprint("ok")\n')
CLOCK_HOOKS = {
    "UserPromptSubmit": [{"hooks": [command("hooks/clock.py")]}],
    "SubagentStart": [{"hooks": [command("hooks/clock.py")]}],
    "PostToolUse": [{"matcher": "ArtifactData", "hooks": [command("hooks/clock.py")]}],
}
# The model-table row for the script: one names an event in its first cell, one names none.
CLOCK_NAMES_EVENT = "| clock (`hooks/clock.py`, UserPromptSubmit only) | haiku, through `decision_watch.invoke_model` | low |\n"
CLOCK_NAMES_NO_EVENT = "| clock (`hooks/clock.py`) | haiku, through `decision_watch.invoke_model` | low |\n"
# A row that names an event clock.py is never registered under: Stop, where only other.py is.
CLOCK_NAMES_STOP = "| clock (`hooks/clock.py`, Stop only) | haiku, through `decision_watch.invoke_model` | low |\n"


# ---- the records page: readers and fixture texts ------------------------------------------------

RECORDS_COLUMNS = ["Slug", "Gist", "Link"]
SECTIONS = ["Mandates", "Rulings", "Build designs", "Unsorted decisions", "Debts", "Plans"]
RECORDS_PAGE = "docs/records.md"  # the generated records page, relative to the root: real_page reads it from the generator's output folder
LINK_TARGET = re.compile(r"\]\(([^)]*)\)")
RULE_MARK = re.compile(r"<!--\s*rule:([a-z0-9][a-z0-9-]*)\s*-->")
KIND_LINE = re.compile(r"^Kind:\s*(process|build)\s*$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")


def unfenced_lines(text):
    """Lines outside fenced blocks. A fence closes on the same character, at least as long, with no text after it.
    Written here from CommonMark, not imported from the generator."""
    fence = None
    for line in text.replace("\r\n", "\n").split("\n"):
        found = FENCE.match(line)
        if fence:
            if found and found.group(1)[0] == fence[0] and len(found.group(1)) >= len(fence) and not found.group(2).strip():
                fence = None
            continue
        if found and not (found.group(1)[0] == "`" and "`" in found.group(2)):
            fence = found.group(1)
            continue
        yield line


def records_rows(text):
    """Rows of every table headed Slug | Gist | Link, each a dict: section (the last '## ' heading above the
    table), slug (backticks off), gist (an escaped pipe unescaped) and link (the target of the first
    markdown link in the Link cell, or "")."""
    rows, section, state = [], "", None
    for line in text.replace("\r\n", "\n").split("\n"):
        if line.startswith("## "):
            section, state = line[3:].strip(), None
            continue
        if not line.lstrip().startswith("|"):
            state = None
            continue
        cells = split_cells(line)
        if state is None:
            if cells == RECORDS_COLUMNS:
                state = "separator"
            continue
        if state == "separator":
            state = "body"
            continue
        cells += [""] * len(RECORDS_COLUMNS)
        found = LINK_TARGET.search(cells[2])
        rows.append({"section": section, "slug": cells[0].strip("`"), "gist": cells[1],
                     "link": found.group(1) if found else ""})
    return rows


def listed(rows):
    """{section: [slug, ...]} in page order."""
    out = {}
    for r in rows:
        out.setdefault(r["section"], []).append(r["slug"])
    return out


def line_of(text, line):
    """The 1-based number of the first line of text that equals line."""
    return text.split("\n").index(line) + 1


RULED = ("# Ruled thing\n\n## The question\n\nWhat is ruled?\n\n## The ruling\n\n"
         "The thing is ruled. More text follows.\n\nKind: process\n")
BUILT = ("# Built thing\n\n## The question\n\nHow is the thing built? Plainly.\n\n"
         "Kind: build\nPlan: plans/plan-a.md#plan-a (linux)\n")
LOOSE = ("# Loose note\n\nThis note has no kind and no\nruling heading. It wraps across lines.\n\n"
         "## Why\n\nBecause.\n")
TITLED = "# Just a title\n\n## Why\n\nBecause.\n"
DEBT = ("# Gap one\n\n- **What.** The check misses one case. It also misses a second.\n"
        "- **Where.** `lint/x.py`.\n- **Decision.** none\n- **Retire.** Cover both.\n")
PLAN = "# Plan: do a thing\n\nOne command does it.\n"
RULES = ("# How I work\n\n**Building.** Never guess an answer the code should give you.<!-- rule:b-one --> "
         "Surface ambiguity instead\nof resolving it silently. Say why.<!-- rule:b-two -->\n\n"
         "Never drop an item without saying so.<!-- rule:b-three -->\n")


def with_records(extra=None):
    """clean() (a catalog that passes) plus one record of each kind. extra: {path: text}; a None drops the path."""
    spec = clean()
    spec.update({"CLAUDE.md": RULES, "decisions/ruled.md": RULED, "decisions/built.md": BUILT,
                 "decisions/loose.md": LOOSE, "decisions/titled.md": TITLED, "debts/gap-one.md": DEBT,
                 "plans/plan-a.md": PLAN})
    for rel, text in (extra or {}).items():
        if text is None:
            spec.pop(rel, None)
        else:
            spec[rel] = text
    return spec


def lean(extra=None):
    """A repo with no catalog part: decisions/ and debts/ only."""
    spec = {"decisions/ruled.md": RULED, "decisions/built.md": BUILT, "decisions/loose.md": LOOSE,
            "debts/gap-one.md": DEBT, "debts/README.md": "# Debts\n\nOne file per debt.\n"}
    spec.update(extra or {})
    return spec


def old_decision(body, title="# Old thing"):
    """A decision whose body sits on line 7, after a blank line."""
    return "%s\n\n## The question\n\nWhat is it?\n\n%s\n" % (title, body)


class ForcedLocalRefspec(unittest.TestCase):
    # FORCED_LOCAL_REFSPEC must find a forced refspec whose destination is a local branch, in the long or the short
    # form (`+main:main` names refs/heads/main to git fetch). It must not find a forced refspec into refs/remotes/,
    # nor a refspec without the plus, which fast-forwards and forces nothing.
    LOCAL = (
        "+refs/heads/main:refs/heads/main",
        "+refs/remotes/origin/main:refs/heads/main",
        "+main:main",
        "+main:refs/heads/main",
        "+refs/heads/main:main",
        "+refs/heads/*:refs/heads/*",
        "+refs/heads/${b}:refs/heads/${b}",
    )
    REMOTE = (
        "+refs/heads/main:refs/remotes/origin/main",
        "+main:refs/remotes/origin/main",
        "+refs/heads/main:remotes/origin/main",
        "refs/remotes/origin/main:refs/heads/main",
    )

    def test_every_forced_local_branch_form_is_found(self):
        missed = [s for s in self.LOCAL if not FORCED_LOCAL_REFSPEC.search(s)]
        self.assertFalse(missed, "FORCED_LOCAL_REFSPEC misses a forced refspec into a local branch: " + ", ".join(missed))

    def test_a_forced_refspec_into_remote_tracking_refs_is_not_found(self):
        found = [s for s in self.REMOTE if FORCED_LOCAL_REFSPEC.search(s)]
        self.assertFalse(found, "FORCED_LOCAL_REFSPEC flags a refspec that is not forced into a local branch: " + ", ".join(found))


class Tree(unittest.TestCase):
    """Cases that build a temp tree and run the generator on it. Holds no test of its own."""

    def tree(self, tree_files):
        root = tempfile.mkdtemp(prefix="hook_catalog_", dir=RUN_DIR)
        self.addCleanup(shutil.rmtree, root, True)
        for rel, text in tree_files.items():
            put(root, rel, text)
        return root

    def publish(self, root):
        """Write every page the generator owns, as a committed repo would hold them: a no-argument run."""
        code, out, err = generator(root)
        self.assertEqual(code, 0, out + err)

    def records_text(self, root):
        """docs/records.md under root. A failure, not an error, while the generator has not written it."""
        path = os.path.join(root, "docs", "records.md")
        if not os.path.exists(path):
            self.fail("docs/records.md was not written")
        return read(path)


class Fixtures(Tree):
    def assert_problem(self, tree_files, *names):
        code, out, err = generator(self.tree(tree_files), "--check")
        self.assertEqual(code, 1, out + err)
        for name in names:
            self.assertIn(name, out + err)

    def rows_of(self, tree_files):
        code, out, err = generator(self.tree(tree_files), "--print")
        self.assertEqual(code, 0, out + err)
        return page_rows(out)

    def test_f1_script_with_no_docstring_fails(self):
        self.assert_problem(files(hooks={"Stop": [{"hooks": [command("hooks/nodoc.py")]}]},
                                  extra={"hooks/nodoc.py": "import os\nprint(os.name)\n"}),
                            "hooks/nodoc.py", "docstring")

    def test_f2_shell_first_code_line_is_not_a_docstring(self):
        self.assert_problem(files(hooks={"Stop": [{"hooks": [command("hooks/shdoc.sh")]}]},
                                  extra={"hooks/shdoc.sh": 'echo "# x"\n'}),
                            "hooks/shdoc.sh", "docstring")

    def test_f3_shell_lone_quote_survives_in_the_docstring(self):
        rows = self.rows_of(files(hooks={"Stop": [{"hooks": [command("hooks/quote.sh")]}]},
                                  extra={"hooks/quote.sh": "# Don't block the session.\necho ok\n"}))
        self.assertIn("Don't block the session.", row_for(rows, "hooks/quote.sh")["What it does"])

    def test_f4_shell_heredoc_after_the_comment_block_is_not_docstring(self):
        rows = self.rows_of(files(hooks={"Stop": [{"hooks": [command("hooks/heredoc.sh")]}]},
                                  extra={"hooks/heredoc.sh": "# Real doc.\ncat <<EOF\n# not doc\nEOF\n"}))
        what = row_for(rows, "hooks/heredoc.sh")["What it does"]
        self.assertIn("Real doc.", what)
        self.assertNotIn("not doc", what)

    def test_f5_shell_multi_line_string_opened_in_code_is_not_docstring(self):
        self.assert_problem(files(hooks={"Stop": [{"hooks": [command("hooks/multi.sh")]}]},
                                  extra={"hooks/multi.sh": 'MSG="start\n# inside string\nend"\n'}),
                            "hooks/multi.sh", "docstring")

    def test_f6_python_string_after_an_import_is_not_docstring(self):
        self.assert_problem(files(hooks={"Stop": [{"hooks": [command("hooks/late.py")]}]},
                                  extra={"hooks/late.py": 'import os\n"""Not the docstring."""\n'}),
                            "hooks/late.py", "docstring")

    def test_f7_prompt_hook_with_empty_prompt_fails(self):
        self.assert_problem(files(hooks={"PreToolUse": [{"matcher": "Bash", "hooks": [judge(prompt="")]}]}),
                            "PreToolUse", "Bash")

    def test_f8_enabled_repo_mod_without_source_fails(self):
        self.assert_problem(files(plugins={"tw@claude-settings": True},
                                  extra={"mods/tw/.claude-plugin/plugin.json": "{}\n"}),
                            "tw")

    def test_f9_skill_without_description_fails(self):
        # Rows: no description key, an empty value, a comment-only value.
        # Named failure: a skill with no usable description passes the page check.
        cases = [
            ("no key", "---\nname: alpha\n---\n\nBody.\n"),
            ("empty value", "---\nname: alpha\ndescription:\n---\n\nBody.\n"),
            ("comment only", skill_md("description: #")),
        ]
        for case, text in cases:
            with self.subTest(case):
                self.assert_problem(files(extra={"skills/alpha/SKILL.md": text}), "alpha", "description")

    def test_f11_folded_description_reads_every_line(self):
        rows = self.rows_of(files(extra={"skills/alpha/SKILL.md": skill_md(
            "description: >\n  Use when testing\n  alpha in folded form.")}))
        self.assertIn("Use when testing alpha in folded form.",
                      row_for(rows, "skills/alpha")["What it does"])

    def test_f12_quoted_description_keeps_colon_space(self):
        rows = self.rows_of(files(extra={"skills/alpha/SKILL.md": skill_md(
            'description: "Use when: CI is slow."')}))
        self.assertIn("Use when: CI is slow.", row_for(rows, "skills/alpha")["What it does"])

    def test_f13_quoted_description_keeps_comment_openers(self):
        rows = self.rows_of(files(extra={"skills/alpha/SKILL.md": skill_md(
            'description: "Use for #tags and // paths."')}))
        self.assertIn("Use for #tags and // paths.", row_for(rows, "skills/alpha")["What it does"])

    def test_f14_lone_quote_in_plain_description_survives(self):
        rows = self.rows_of(files(extra={"skills/alpha/SKILL.md": skill_md(
            "description: Don't use this for CI.")}))
        self.assertIn("Don't use this for CI.", row_for(rows, "skills/alpha")["What it does"])

    def test_f15_rule_line_in_the_body_does_not_end_the_frontmatter(self):
        rows = self.rows_of(files(extra={"skills/alpha/SKILL.md": skill_md(
            "description: Real description.", body="Body.\n\n---\n\ndescription: Fake one.\n")}))
        what = row_for(rows, "skills/alpha")["What it does"]
        self.assertIn("Real description.", what)
        self.assertNotIn("Fake one.", what)

    def test_f16_argument_hint_with_pipes_and_brackets_does_not_break_the_read(self):
        rows = self.rows_of(files(extra={"skills/alpha/SKILL.md": skill_md(
            'argument-hint: "[a|b] [target]"\ndescription: Real description.')}))
        self.assertIn("Real description.", row_for(rows, "skills/alpha")["What it does"])

    def test_f17_script_calling_invoke_model_needs_its_own_table_row(self):
        self.assert_problem(files(hooks={"Stop": [{"hooks": [command("hooks/judge.py")]}]},
                                  extra={"hooks/judge.py": '"""Judge."""\nfrom decision_watch import invoke_model\ninvoke_model("x")\n'}),
                            "hooks/judge.py")

    def test_f18_stale_page_fails(self):
        root = self.tree(clean())
        self.publish(root)
        put(root, "hooks/ok.py", '"""Does another thing now."""\nprint("ok")\n')
        code, out, err = generator(root, "--check")
        self.assertEqual(code, 1, out + err)
        self.assertTrue("stale" in (out + err).lower() or "docs/catalog.md" in out + err, out + err)

    def test_f19_clean_tree_passes_silently(self):
        root = self.tree(clean())
        self.publish(root)
        self.assertEqual(generator(root, "--check"), (0, "", ""))

    def test_f20_settings_json_unreadable_exits_2_and_names_it(self):
        tree_files = clean()
        del tree_files["settings.json"]
        code, out, err = generator(self.tree(tree_files), "--check")
        self.assertEqual(code, 2, out + err)
        self.assertIn("settings.json", out + err)

    def test_f22_mod_with_empty_readme_fails(self):
        self.assert_problem(files(plugins={"tw@claude-settings": True}, extra={
            "mods/tw/.claude-plugin/plugin.json": "{}\n",
            "mods/tw/README.md": "# tw\n\n",
        }), "tw")


# ---- helper cases: these pass today and pin the readers the cases above rely on ---------------

    def test_f23_inline_command_with_no_summary_fails_check(self):
        hooks = dict(CLEAN_HOOKS)
        hooks["Notification"] = [{"hooks": [{"type": "command", "command": "echo inline-with-no-summary"}]}]
        spec = clean()
        spec["settings.json"] = json.dumps({"hooks": hooks, "enabledPlugins": {"tw@claude-settings": True}})
        code, out, err = generator(self.tree(spec), "--check")
        text = out + err
        self.assertEqual(code, 1, text)
        self.assertNotIn("Traceback", text)
        lines = [line for line in text.splitlines() if line.startswith("Notification")]
        self.assertTrue(any("summary" in line for line in lines), text)

    def test_f24_inline_command_with_a_summary_renders_it(self):
        command = "echo inline-with-summary"
        hooks = dict(CLEAN_HOOKS)
        hooks["Notification"] = [{"hooks": [{"type": "command", "command": command}]}]
        spec = clean()
        spec["settings.json"] = json.dumps({"hooks": hooks, "enabledPlugins": {"tw@claude-settings": True}})
        spec["lint/hook_catalog_inline.json"] = json.dumps({sidecar_key("Notification", command): "Says one plain thing."})
        row = row_for(self.rows_of(spec), "inline: Notification")
        self.assertEqual(row["What it does"], "Says one plain thing.")
        self.assertEqual((row["Event"], row["Model"], row["Effort"]), ("Notification", "no model", "n/a"))

    # Cases F25-F29. The sidecar key is the label, " #", and 8 hex digits of the command's SHA-256.
    # F25 and F28 pin the Modes and duplicate-key checks. F29 pins the orphan check.

    def test_f25_one_script_under_two_flags_does_not_share_one_summary(self):
        # A script registered twice with different flags. Under exit 0 the two rows may not show the
        # same text. Refusing, with the script named, is also allowed: a page cannot tell which mode.
        hooks = {"Stop": [{"hooks": [{"type": "command", "command": command("hooks/modes.py")["command"] + " " + flag}]}
                          for flag in ("--nudge", "--reorient")]}
        root = self.tree(files(hooks=hooks, extra={
            "hooks/modes.py": '"""Hands off the session on --nudge, and reorients the agent on --reorient."""\nimport sys\nprint(sys.argv)\n'}))
        code, out, err = generator(root, "--print")
        if code != 0:
            self.assertIn("hooks/modes.py", out + err, out + err)
            return
        rows = [r for r in page_rows(out) if r["Key"].strip("`") == "hooks/modes.py"]
        self.assertEqual(len(rows), 2, out + err)
        self.assertNotEqual(rows[0]["What it does"], rows[1]["What it does"],
                            "both registrations show one summary: " + rows[0]["What it does"])

    def test_f26_changed_inline_command_fails_check_until_its_summary_is_keyed(self):
        # A changed command changes its sidecar key. --check fails, and names the new key, until a
        # person reviews the summary and keys it to the new text. Then the page matches and the check passes.
        def settings(text):
            hooks = dict(CLEAN_HOOKS, Notification=[{"hooks": [{"type": "command", "command": text}]}])
            return json.dumps({"hooks": hooks, "enabledPlugins": {"tw@claude-settings": True}})
        spec = clean()
        spec["settings.json"] = settings("echo one")
        spec["lint/hook_catalog_inline.json"] = json.dumps({sidecar_key("Notification", "echo one"): "Says one plain thing."})
        root = self.tree(spec)
        self.publish(root)
        put(root, "settings.json", settings("echo two-changed"))
        new_key = sidecar_key("Notification", "echo two-changed")
        code, out, err = generator(root, "--check")
        self.assertEqual(code, 1, out + err)
        self.assertIn(new_key, out + err)
        put(root, "lint/hook_catalog_inline.json", json.dumps({new_key: "Says one plain thing."}))
        self.publish(root)
        self.assertEqual(generator(root, "--check"), (0, "", ""))

    def test_f27_two_inline_commands_under_one_label_both_carry_summaries(self):
        # Two inline commands, same event, matcher and if. Their labels match, so their hash keys tell them
        # apart. Each must carry its own summary, and the page must check green.
        hooks = dict(CLEAN_HOOKS, Notification=[{"hooks": [
            {"type": "command", "command": "echo first"}, {"type": "command", "command": "echo second"}]}])
        spec = clean()
        spec["settings.json"] = json.dumps({"hooks": hooks, "enabledPlugins": {"tw@claude-settings": True}})
        spec["lint/hook_catalog_inline.json"] = json.dumps({
            sidecar_key("Notification", "echo first"): "First summary.",
            sidecar_key("Notification", "echo second"): "Second summary."})
        root = self.tree(spec)
        code, out, err = generator(root, "--print")
        self.assertEqual(code, 0, out + err)
        got = sorted(r["What it does"] for r in page_rows(out) if r["Kind"] == "hook" and r["Event"] == "Notification")
        self.assertEqual(got, ["First summary.", "Second summary."], out + err)
        self.publish(root)
        self.assertEqual(generator(root, "--check"), (0, "", ""))

    def test_f28_duplicate_sidecar_key_fails_check(self):
        # json.loads keeps the last of two equal keys without a word. The file then says two things.
        command = "echo one"
        key = sidecar_key("Notification", command)
        hooks = dict(CLEAN_HOOKS, Notification=[{"hooks": [{"type": "command", "command": command}]}])
        spec = clean()
        spec["settings.json"] = json.dumps({"hooks": hooks, "enabledPlugins": {"tw@claude-settings": True}})
        spec["lint/hook_catalog_inline.json"] = '{"%s": "First summary.", "%s": "Second summary."}' % (key, key)
        root = self.tree(spec)
        _code, out, err = generator(root, "--print")
        put(root, "docs/catalog.md", out)
        code, out, err = generator(root, "--check")
        self.assertEqual(code, 1, out + err)
        self.assertIn(key, out + err)
        self.assertNotIn("Traceback", out + err)

    def test_f29_orphan_sidecar_key_fails_check(self):
        # Guard: an entry that names no inline command fails --check, and the message names the key.
        hooks = dict(CLEAN_HOOKS, Notification=[{"hooks": [{"type": "command", "command": "echo one"}]}])
        spec = clean()
        spec["settings.json"] = json.dumps({"hooks": hooks, "enabledPlugins": {"tw@claude-settings": True}})
        spec["lint/hook_catalog_inline.json"] = json.dumps(
            {sidecar_key("Notification", "echo one"): "Says one plain thing.", "PreToolUse matcher=Gone #00000000": "Orphan."})
        self.assert_problem(spec, "PreToolUse matcher=Gone")

    # Cases F30 and F31. A model-table row that names an event gives its model to that event's row
    # alone. A row that names no event gives it to every row of the script. F31 passes today: a guard.

    def test_f30_a_table_row_that_names_an_event_gives_its_model_to_that_event_only(self):
        rows = self.rows_of(files(hooks=CLOCK_HOOKS, extra={
            "hooks/clock.py": CLOCK_DOC, "decisions/agent-model-cap.md": TABLE_TEXT + CLOCK_NAMES_EVENT}))
        got = {r["Event"]: (r["Model"], r["Effort"]) for r in rows if r["Key"].strip("`") == "hooks/clock.py"}
        self.assertEqual(sorted(got), ["PostToolUse", "SubagentStart", "UserPromptSubmit"],
                         "the script needs one row per registration")
        self.assertEqual(got, {"PostToolUse": ("no model", "n/a"),
                               "SubagentStart": ("no model", "n/a"),
                               "UserPromptSubmit": ("haiku", "low")},
                         "the row names UserPromptSubmit: only that row takes its model, the other events call no model")

    def test_f31_a_table_row_that_names_no_event_gives_its_model_to_every_row_of_the_script(self):
        rows = self.rows_of(files(hooks=CLOCK_HOOKS, extra={
            "hooks/clock.py": CLOCK_DOC, "decisions/agent-model-cap.md": TABLE_TEXT + CLOCK_NAMES_NO_EVENT}))
        got = sorted((r["Event"], r["Model"], r["Effort"]) for r in rows if r["Key"].strip("`") == "hooks/clock.py")
        self.assertEqual([e for e, _m, _f in got], ["PostToolUse", "SubagentStart", "UserPromptSubmit"],
                         "the script needs one row per registration")
        self.assertEqual(got, [("PostToolUse", "haiku", "low"), ("SubagentStart", "haiku", "low"),
                               ("UserPromptSubmit", "haiku", "low")],
                         "a row that names no event must give its model to every row of the script")

    # Case F32. A row that names an event its script never registers is a problem line. The check
    # reads the registrations, so a row for Stop on a script registered under other events fails.

    def test_f32_a_table_row_that_names_an_event_its_script_never_registers_is_a_problem(self):
        self.assert_problem(files(hooks={**CLOCK_HOOKS, "Stop": [{"hooks": [command("hooks/other.py")]}]}, extra={
            "hooks/clock.py": CLOCK_DOC, "hooks/other.py": '"""Does one other thing."""\nprint("ok")\n',
            "decisions/agent-model-cap.md": TABLE_TEXT + CLOCK_NAMES_STOP}),
            "hooks/clock.py", "Stop")


# ---- the records page: the generator on temp trees ---------------------------------------------

GIST_CASES = [
    ("ruling beats question", "# T\n\n## The question\n\nWhat?\n\n## The ruling\n\nIt is so. Yes.\n\nKind: process\n",
     "It is so."),
    ("plain Ruling heading", "# T\n\n## Ruling\n\nIt is so. Yes.\n\nKind: process\n", "It is so."),
    ("question only", "# T\n\n## The question\n\nHow does it work? It does.\n\nKind: process\n", "How does it work?"),
    ("a sentence that wraps", "# T\n\n## The ruling\n\nThe ruling wraps\nacross two lines. Then it ends.\n\nKind: process\n",
     "The ruling wraps across two lines."),
    ("list item first", "# T\n\n## The ruling\n\n- The installer writes each file first. Then it renames.\n- Second item.\n\nKind: process\n",
     "The installer writes each file first."),
    ("lone quote", "# T\n\n## The ruling\n\nDon't block the session. Ever.\n\nKind: process\n", "Don't block the session."),
    ("quoted ruling that ends its block", '# T\n\n## The ruling\n\nOwner ruling, 2026-10-13 23:41 CDT: "End condition at start."\n\n- A call needs a note.\n\nKind: process\n',
     'Owner ruling, 2026-10-13 23:41 CDT: "End condition at start."'),
    ("a heading inside a fence is no heading", "# T\n\n```\n## The ruling\n\nFake ruling. No.\n```\n\n## The question\n\nReal question?\n\nKind: process\n",
     "Real question?"),
    ("a first paragraph that opens with bold text keeps it", "# T\n\n**Changed in part on 2026-09-28** by `other-rule`, the rule stays. Second.\n\nKind: process\n",
     "**Changed in part on 2026-09-28** by `other-rule`, the rule stays."),
]

# A record with a fenced example of both kinds, then one real line: only the unfenced Kind line counts.
FENCED_KINDS = ("# T\n\n## The ruling\n\nIt is so.\n\n```\nKind: build\nPlan: <path>#<slug> (<platform>)\n\n"
                "Kind: process\nHome: rule:<id>\n```\n\nKind: process\nHome: lint/x.py\n")


# The tail of a record in q_max's shape: YAML frontmatter comes first (fm_record), then a refs fence,
# the Kind and Home lines, and plain prose with no H1.
FM_TAIL = ("\n```refs\nentries: D-070, D-479\n```\n\nKind: process\nHome: rule:git-main-only-by-pr\n\n"
           "The owner ruled on 2026-10-03, in chat: \"merge it\". The grant is one session's.\n\n"
           "No other session holds it.\n")


def fm_record(keys, tail=FM_TAIL):
    """A record that opens with a frontmatter block on line 1. keys: its lines, joined by newlines."""
    return "---\n%s\n---\n%s" % (keys, tail)


class RecordsPage(Tree):
    def rows(self, extra=None):
        root = self.tree(with_records(extra))
        self.publish(root)
        return records_rows(self.records_text(root))

    def test_a1_each_record_is_listed_once_under_its_kind(self):
        # The model table (decisions/agent-model-cap.md in the fixture) has no Kind line, so it is unsorted.
        self.assertEqual(listed(self.rows()), {
            "Mandates": ["b-one", "b-two", "b-three"],
            "Rulings": ["ruled"],
            "Build designs": ["built"],
            "Unsorted decisions": ["agent-model-cap", "loose", "titled"],
            "Debts": ["gap-one"],
            "Plans": ["plan-a"],
        })

    def test_a2_each_row_holds_a_one_sentence_gist(self):
        want = {
            ("Rulings", "ruled"): "The thing is ruled.",
            ("Build designs", "built"): "How is the thing built?",
            ("Unsorted decisions", "loose"): "This note has no kind and no ruling heading.",
            ("Unsorted decisions", "titled"): "Just a title",
            ("Debts", "gap-one"): "The check misses one case.",
            ("Plans", "plan-a"): "Plan: do a thing",
            ("Mandates", "b-one"): "Never guess an answer the code should give you.",
            ("Mandates", "b-two"): "Surface ambiguity instead of resolving it silently.",
            ("Mandates", "b-three"): "Never drop an item without saying so.",
        }
        got = {(r["section"], r["slug"]): r["gist"] for r in self.rows()}
        for key, gist in want.items():
            self.assertEqual(got.get(key), gist, key)

    def test_a3_each_row_links_to_its_file(self):
        folder = {"Rulings": "decisions", "Build designs": "decisions", "Unsorted decisions": "decisions",
                  "Debts": "debts", "Plans": "plans"}
        rows = self.rows()
        self.assertTrue(rows)
        for r in rows:
            want = "../CLAUDE.md" if r["section"] == "Mandates" else "../%s/%s.md" % (folder[r["section"]], r["slug"])
            self.assertEqual(r["link"], want, (r["section"], r["slug"]))

    def test_a4_rows_come_in_a_fixed_order(self):
        # Mandates in CLAUDE.md order, so a topic stays together. Every other kind sorted by slug, so a
        # Windows write and a Linux check agree whatever order the folder lists.
        got = listed(self.rows({
            "decisions/zeta.md": LOOSE, "decisions/alpha.md": LOOSE, "decisions/mid.md": LOOSE,
            "debts/z-gap.md": DEBT, "debts/a-gap.md": DEBT,
            "CLAUDE.md": "# R\n\nZ rule.<!-- rule:z-last -->\n\nA rule.<!-- rule:a-first -->\n"}))
        self.assertEqual(got["Mandates"], ["z-last", "a-first"])
        self.assertEqual(got["Unsorted decisions"], ["agent-model-cap", "alpha", "loose", "mid", "titled", "zeta"])
        self.assertEqual(got["Debts"], ["a-gap", "gap-one", "z-gap"])

    def test_a5_a_readme_and_a_non_markdown_file_are_no_records(self):
        got = listed(self.rows({"debts/README.md": "# Debts\n\nNo longer a store.\n\nSuperseded by nothing.\n",
                                "debts/notes.txt": "A note.\n", "decisions/.gitkeep": ""}))
        self.assertEqual(got["Debts"], ["gap-one"])
        self.assertNotIn("README", got["Debts"])

    def test_a6_one_slug_in_two_kinds_gets_two_rows(self):
        got = listed(self.rows({"decisions/shared.md": RULED, "debts/shared.md": DEBT}))
        self.assertIn("shared", got["Rulings"])
        self.assertIn("shared", got["Debts"])

    def test_a7_a_decision_gist_comes_from_its_ruling_else_its_question(self):
        extra = {"decisions/g%d.md" % i: text for i, (_name, text, _gist) in enumerate(GIST_CASES)}
        got = {r["slug"]: r["gist"] for r in self.rows(extra) if r["section"] == "Rulings"}
        for i, (name, _text, gist) in enumerate(GIST_CASES):
            with self.subTest(name):
                self.assertEqual(got.get("g%d" % i), gist)

    def test_a8_a_kind_line_counts_outside_fences_only(self):
        got = listed(self.rows({"decisions/fenced.md": FENCED_KINDS,
                                "decisions/only-fenced.md": "# T\n\nBody sentence.\n\n```\nKind: process\n```\n"}))
        self.assertIn("fenced", got["Rulings"])
        self.assertNotIn("fenced", got["Build designs"])
        self.assertIn("only-fenced", got["Unsorted decisions"])
        self.assertNotIn("only-fenced", got["Rulings"])

    def test_a9_a_kind_the_generator_does_not_know_is_unsorted_or_a_named_problem(self):
        root = self.tree(with_records({"decisions/odd.md": "# T\n\nBody sentence.\n\nKind: other\n"}))
        code, out, err = generator(root)
        if code != 0:
            self.assertEqual(code, 1, out + err)
            self.assertIn("decisions/odd.md", out + err)
            return
        self.assertIn("odd", listed(records_rows(self.records_text(root))).get("Unsorted decisions", []))

    def test_a10_a_rule_marker_in_code_or_a_fence_is_no_mandate(self):
        claude = ("# Rules\n\n**Scan.** Write `<!-- rule:fake-code -->` after each rule.<!-- rule:real-one -->\n\n"
                  "```text\n<!-- rule:fake-fence -->\n```\n\nDon't use a ` here.<!-- rule:after-tick -->\n")
        rows = [r for r in self.rows({"CLAUDE.md": claude}) if r["section"] == "Mandates"]
        self.assertEqual([r["slug"] for r in rows], ["real-one", "after-tick"])
        self.assertEqual(rows[0]["gist"], "Write `<!-- rule:fake-code -->` after each rule.")
        self.assertEqual(rows[1]["gist"], "Don't use a ` here.")

    def test_a11_a_gist_with_a_pipe_a_quote_and_comment_openers_stays_one_cell(self):
        what = "A pipe a|b and `c|d` stay, Don't break, // and # too, `<!-- x -->` as well."
        debt = DEBT.replace("The check misses one case. It also misses a second.", what)
        got = {(r["section"], r["slug"]): r["gist"] for r in self.rows({"debts/gap-one.md": debt})}
        self.assertEqual(got[("Debts", "gap-one")], what)

    def test_a12_crlf_and_a_bom_leave_no_mark_in_a_gist(self):
        debt = "﻿" + DEBT.replace("\n", "\r\n")
        got = {(r["section"], r["slug"]): r["gist"] for r in self.rows({"debts/gap-one.md": debt})}
        self.assertEqual(got[("Debts", "gap-one")], "The check misses one case.")

    def test_a13_a_record_with_no_text_is_a_problem_that_names_it(self):
        no_what = "# Gap\n\n- **Where.** `lint/x.py`.\n- **Decision.** none\n- **Retire.** Cover it.\n"
        for rel, text in (("debts/no-what.md", no_what), ("decisions/empty.md", "\n")):
            with self.subTest(rel):
                code, out, err = generator(self.tree(with_records({rel: text})))
                self.assertEqual(code, 1, out + err)
                self.assertIn(rel, out + err)
                self.assertNotIn("Traceback", out + err)

    def test_a14_a_record_that_cannot_be_read_is_exit_2_and_named(self):
        root = self.tree(with_records())
        with open(os.path.join(root, "decisions", "bad.md"), "wb") as handle:
            handle.write(b"# Bad\n\n\xff\xfe\x00 not utf-8\n")
        code, out, err = generator(root)
        self.assertEqual(code, 2, out + err)
        self.assertIn("decisions/bad.md", out + err)

    def test_a15_a_short_first_ruling_block_gives_the_question_sentence(self):
        # Kind: process throughout. A ruling's first block of under 4 words
        # ("Yes.", "Owner, 2026-10-11:") gives the first sentence of "## The question". A 4-word block stays (green pin).
        cases = [
            ("a bare yes", "Does the guard run first? It does.", "Yes.", "Does the guard run first?"),
            ("a 3-word block", "Is the page rebuilt at merge? Yes.", "Yes, it is.", "Is the page rebuilt at merge?"),
            ("a dated owner line, then a short block", "Is the page rebuilt at merge? Yes.",
             "Owner, 2026-10-11:\n\nYes.\n\nThe page is rebuilt at merge.", "Is the page rebuilt at merge?"),
            ("a 4-word block stays", "What runs first? The guard.", "The guard runs first.", "The guard runs first."),
        ]
        extra = {"decisions/r%d.md" % i: "# T\n\n## The question\n\n%s\n\n## The ruling\n\n%s\n\nKind: process\n" % (q, r)
                 for i, (_name, q, r, _gist) in enumerate(cases)}
        got = {r["slug"]: r["gist"] for r in self.rows(extra) if r["section"] == "Rulings"}
        for i, (name, _q, _r, gist) in enumerate(cases):
            with self.subTest(name):
                self.assertEqual(got.get("r%d" % i), gist)

    def test_a16_the_notes_file_in_debts_is_no_record(self):
        # A finding too unlikely to hit is one line in the notes file, not a debt. The notes file has no
        # **What.** line, and the page must not refuse it.
        notes = "# Notes\n\n- A finding too unlikely to hit. Decision: none.\n"
        root = self.tree(with_records({"debts/notes.md": notes}))
        code, out, err = generator(root)
        self.assertEqual(code, 0, out + err)
        self.assertEqual(listed(records_rows(self.records_text(root)))["Debts"], ["gap-one"])

    def gist_of(self, rel, text):
        """The one gist the page holds for the record at rel. A generator that refuses the record fails the case,
        and its message names the file and the problem."""
        slug = os.path.basename(rel)[:-3]
        return {r["slug"]: r["gist"] for r in self.rows({rel: text})}[slug]

    def test_a17_a_frontmatter_title_is_the_gist(self):
        title = "The primary orchestrator alone holds a standing merge grant"
        text = fm_record("id: D-705\nslug: fm-title\ntitle: %s\ndate: 2026-10-03" % title)
        self.assertEqual(self.gist_of("decisions/fm-title.md", text), title)

    def test_a18_a_quoted_frontmatter_title_loses_its_quotes(self):
        # 211 of the 569 real q_max records quote the title. The gist must not carry the quotes.
        text = fm_record('id: D-504\nslug: fm-quoted\ntitle: "A band around 80, outside the tier"\ndate: 2026-09-23')
        self.assertEqual(self.gist_of("decisions/fm-quoted.md", text), "A band around 80, outside the tier")

    def test_a19_frontmatter_with_a_title_and_no_body_gives_the_title(self):
        text = fm_record("id: D-1\nslug: fm-bare\ntitle: A title with no body", tail="")
        self.assertEqual(self.gist_of("decisions/fm-bare.md", text), "A title with no body")

    def test_a20_frontmatter_with_no_title_falls_to_the_h1(self):
        # Green pin: with no title to read, the H1 rule holds as it does with no frontmatter.
        text = fm_record("id: D-9\nslug: fm-no-title\ndate: 2026-10-03",
                         tail="\n# The H1 text\n\nThe first paragraph under the H1. A second sentence.\n\nKind: process\n")
        self.assertEqual(self.gist_of("decisions/fm-no-title.md", text), "The first paragraph under the H1.")

    def assert_no_gist(self, records):
        """Each record {rel: text}, which holds no H1, ruling or question, lands in problems with no gist."""
        code, out, err = generator(self.tree(with_records(records)))
        said = out + err
        for rel in records:
            with self.subTest(rel):
                self.assertEqual(code, 1, said)
                self.assertIn("%s: no text to make a gist from" % rel, said)

    def test_a21_a_dashed_block_below_line_1_is_no_frontmatter(self):
        # A `---` block after other text is prose, and its title is no gist. The second record has a key line before
        # any `---`: the one shape that a missing line-1 guard would still read as a title.
        self.assert_no_gist({"decisions/fm-late.md": "Some prose.\n\n---\ntitle: x\n---\n",
                             "decisions/fm-key-first.md": "Some prose.\ntitle: x\n\n---\n"})

    def test_a22_a_title_with_comment_openers_and_a_lone_quote_stays_whole(self):
        # Scanner case (building-scanner-respects-strings): `//`, `/*` and `#` in a quoted title are text, and the
        # apostrophe in "Don't" opens no string.
        title = "Don't write // or /* or # in a title"
        text = fm_record('id: D-2\nslug: fm-openers\ntitle: "%s"' % title)
        self.assertEqual(self.gist_of("decisions/fm-openers.md", text), title)

    def test_a23_a_title_reads_as_the_shared_frontmatter_reader_reads_it(self):
        # frontmatter_description reads these same quote, comment and block-scalar forms in a skill's frontmatter.
        cases = [
            ("an escaped quote", 'title: "A pending market add reads \\"SLC New Market: Salt Lake City.\\""',
             'A pending market add reads "SLC New Market: Salt Lake City."'),
            ("a folded block scalar ends at the next key", "title: >\n  An indented title line", "An indented title line"),
            ("a trailing comment after a quoted title", 'title: "Foo" # note', "Foo"),
            ("a doubled single quote", "title: 'It''s'", "It's"),
        ]
        extra = {"decisions/fm-shared-%d.md" % i: fm_record("id: D-%d\n%s\ndate: 2026-10-03" % (i, keys))
                 for i, (_name, keys, _gist) in enumerate(cases)}
        got = {r["slug"]: r["gist"] for r in self.rows(extra)}
        for i, (name, _keys, gist) in enumerate(cases):
            with self.subTest(name):
                self.assertEqual(got.get("fm-shared-%d" % i), gist)

    def test_a24_a_block_that_closes_or_never_closes_gives_no_title(self):
        # The closing `---` ends the block, so a later `title:` line is body text. An unterminated block is no
        # frontmatter, as frontmatter_description reads it.
        self.assert_no_gist({"decisions/fm-closed.md": fm_record("id: 1", tail="\ntitle: body\n"),
                             "decisions/fm-open.md": "---\nid: D-3\ntitle: Never closed\n\nSome prose.\n"})


# A lane is named like any branch. Only refs/heads/main is main, so a lane whose name starts with main is still a lane.
LANE_RUNS = ("retire-run-records-waiver", "fix/main", "main-fix")


def dispatched(branch):
    """The variables Actions sets on a workflow_dispatch run of one branch, with no base ref."""
    return {"GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_REF": "refs/heads/" + branch, "GITHUB_REF_NAME": branch}


# Runs that are not a lane's dispatch: a dispatch of main (even with a lane's name in GITHUB_REF_NAME), a dispatch of an
# empty branch, a dispatch of a tag, and a push of a lane. Each is no waived run and is red from --check on a stale page.
NOT_A_LANE_RUNS = (
    ("dispatch of main with a lane in GITHUB_REF_NAME", {"GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_REF": "refs/heads/main", "GITHUB_REF_NAME": "lane"}),
    ("dispatch of an empty branch", {"GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_REF": "refs/heads/", "GITHUB_REF_NAME": ""}),
    ("dispatch of a tag", {"GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_REF": "refs/tags/v1", "GITHUB_REF_NAME": "v1"}),
    ("push of a lane", {"GITHUB_EVENT_NAME": "push", "GITHUB_REF": "refs/heads/lane", "GITHUB_REF_NAME": "lane"}),
)


class RecordsStale(Tree):
    def published(self, extra=None):
        root = self.tree(with_records(extra))
        self.publish(root)
        self.assertEqual(generator(root, "--check"), (0, "", ""))
        return root

    def listed_tree(self, gitignore):
        """A published tree that git holds, with a committed root .gitignore of text `gitignore`. Git does not track the
        pages that the file lists, so each of them is an ignored local copy."""
        root = self.published()
        put(root, ".gitignore", gitignore)
        fixture_git(root, "init", "-q")
        fixture_git(root, "add", "-A")
        fixture_git(root, "commit", "-q", "--no-verify", "-m", "pages")
        return root

    def untracked_tree(self, gitignore=None, commit_gitignore=True, nested=None, exclude=None):
        """A tree whose records page is on disk, untracked, and stale. `gitignore` is the root .gitignore, committed
        unless commit_gitignore is False, which leaves it untracked. `nested` is the text of docs/.gitignore, committed.
        `exclude` is the text of .git/info/exclude."""
        root = self.published()
        if gitignore is not None and commit_gitignore:
            put(root, ".gitignore", gitignore)
        if nested is not None:
            put(root, "docs/.gitignore", nested)
        fixture_git(root, "init", "-q")
        fixture_git(root, "add", "-A")
        fixture_git(root, "commit", "-q", "--no-verify", "-m", "pages")
        fixture_git(root, "rm", "-q", "--cached", "--ignore-unmatch", "docs/records.md")
        fixture_git(root, "commit", "-q", "--no-verify", "--allow-empty", "-m", "records page untracked")
        if exclude is not None:
            put(root, ".git/info/exclude", exclude)
        if gitignore is not None and not commit_gitignore:
            put(root, ".gitignore", gitignore)
        put(root, "debts/new-gap.md", DEBT.replace("Gap one", "New gap"))  # the page on disk is now stale
        return root

    def check_exit(self, root, name, want):
        """Run the plain check on root: exit `want`, naming docs/records.md when red and printing nothing when green."""
        code, out, err = generator(root, "--check")
        self.assertEqual(code, want, "%s: exit %d, want %d:\n%s%s" % (name, code, want, out, err))
        if want:
            self.assertIn("docs/records.md", out + err, name)
        else:
            self.assertEqual(out + err, "", "%s prints: %s" % (name, out + err))

    def test_b1_a_new_debt_fails_the_check_until_the_page_is_written_again(self):
        root = self.published()
        put(root, "debts/new-gap.md", DEBT.replace("Gap one", "New gap"))
        code, out, err = generator(root, "--check")
        self.assertEqual(code, 1, out + err)
        self.assertIn("docs/records.md", out + err)
        self.assertIn("stale", (out + err).lower())
        self.publish(root)
        self.assertEqual(generator(root, "--check"), (0, "", ""))
        self.assertIn("new-gap", listed(records_rows(self.records_text(root)))["Debts"])

    def test_b2_every_kind_of_change_makes_the_page_stale(self):
        changes = {
            "a debt is added": lambda root: put(root, "debts/new-gap.md", DEBT),
            "a debt is deleted": lambda root: os.remove(os.path.join(root, "debts", "gap-one.md")),
            "a debt's What changes": lambda root: put(
                root, "debts/gap-one.md", DEBT.replace("The check misses one case.", "The check misses two cases.")),
            "a decision is added": lambda root: put(root, "decisions/new.md", LOOSE),
            "a decision gains a Kind line": lambda root: put(root, "decisions/loose.md", LOOSE + "\nKind: process\n"),
            "a plan is added": lambda root: put(root, "plans/new.md", PLAN),
            "a rule marker is added": lambda root: put(root, "CLAUDE.md", RULES + "\nShip it.<!-- rule:b-four -->\n"),
            "a rule marker is deleted": lambda root: put(root, "CLAUDE.md", RULES.replace("<!-- rule:b-three -->", "")),
        }
        for name, change in changes.items():
            with self.subTest(name):
                root = self.published()
                change(root)
                code, out, err = generator(root, "--check")
                self.assertEqual(code, 1, out + err)
                self.assertIn("docs/records.md", out + err)
                self.publish(root)
                self.assertEqual(generator(root, "--check"), (0, "", ""))

    def test_b3_a_hand_edit_of_the_page_is_stale(self):
        root = self.published()
        put(root, "docs/records.md", self.records_text(root) + "\nA hand-written line.\n")
        code, out, err = generator(root, "--check")
        self.assertEqual(code, 1, out + err)
        self.assertIn("docs/records.md", out + err)

    def test_b4_the_check_reads_both_pages(self):
        # A stale copy of either page is refused on a plain run. A missing copy passes: b7 and b10 pin that.
        for rel in ("docs/catalog.md", "docs/records.md"):
            with self.subTest(rel):
                root = self.published()
                self.assertTrue(os.path.exists(os.path.join(root, *rel.split("/"))), "%s was not written" % rel)
                put(root, rel, "# stale copy\n")
                code, out, err = generator(root, "--check")
                self.assertEqual(code, 1, out + err)
                self.assertIn(rel, out + err)

    def test_b5_a_write_on_a_current_page_changes_nothing(self):
        root = self.published()
        before = self.records_text(root)
        self.publish(root)
        self.assertEqual(self.records_text(root), before)

    # Merge-time rebuild: the merge rewrites the page, so a pull request
    # run does not fail on a stale one. The stamp engine reads a pull request run from GITHUB_BASE_REF or a
    # GITHUB_REF under refs/pull/, and each alone counts.
    PULL_REQUEST_RUNS = ({"GITHUB_BASE_REF": "main"}, {"GITHUB_REF": "refs/pull/12/merge"},
                         {"GITHUB_BASE_REF": "main", "GITHUB_REF": "refs/pull/12/merge"})
    # Every kind of run: the pull request runs, no Actions variables, a push and a dispatch of main, and each run that is
    # no lane's dispatch.
    ANY_RUN = (("no Actions variables", {}), ("push of main", {"GITHUB_REF": "refs/heads/main"}),
               ("dispatch of main", dispatched("main"))) + NOT_A_LANE_RUNS + tuple(
                   ("pull request %d" % i, env) for i, env in enumerate(PULL_REQUEST_RUNS))

    def test_b6_on_a_pull_request_a_stale_page_is_not_red(self):
        for pr_env in self.PULL_REQUEST_RUNS:
            with self.subTest(pr_env):
                root = self.published()
                put(root, "debts/new-gap.md", DEBT.replace("Gap one", "New gap"))
                self.assertEqual(generator(root, "--check", env=pr_env), (0, "", ""))

    # A missing records page passes only when the tracked .gitignore lists it, so git holds no copy and the page is off the
    # tree. Unlisted, it is judged as before: a pull request run waives it, and every other run is red.
    def test_b7_a_missing_records_page_is_red_off_a_pull_request_unless_gitignore_lists_it(self):
        pulls = {"pull request %d" % i for i in range(len(self.PULL_REQUEST_RUNS))}
        for name, env in self.ANY_RUN:
            want = 0 if name in pulls else 1
            with self.subTest("not listed, " + name):
                root = self.published()
                self.records_text(root)  # a failure, not an error, while the page is not written
                os.remove(os.path.join(root, "docs", "records.md"))
                code, out, err = generator(root, "--check", env=env)
                self.assertEqual(code, want, "an unlisted missing records page: exit %d, want %d on %s:\n%s%s" % (code, want, name, out, err))
                if want:
                    self.assertIn("docs/records.md", out + err, name)
                else:
                    self.assertEqual(out + err, "", "a waived missing records page prints on %s: %s" % (name, out + err))
            with self.subTest("listed, " + name):
                root = self.listed_tree("docs/records.md\n")
                os.remove(os.path.join(root, "docs", "records.md"))
                code, out, err = generator(root, "--check", env=env)
                self.assertEqual(code, 0, "a listed missing records page is red on %s:\n%s%s" % (name, out, err))
                self.assertEqual(out + err, "", "a listed missing records page prints on %s: %s" % (name, out + err))

    def test_b8_on_a_push_to_the_default_branch_a_stale_page_is_red(self):
        # The signal that a merge made without the tool, or a failed rebuild, left main with a stale index.
        root = self.published()
        put(root, "debts/new-gap.md", DEBT.replace("Gap one", "New gap"))
        for push_env in ({"GITHUB_REF": "refs/heads/main"}, {"GITHUB_REF": "refs/heads/main", "GITHUB_EVENT_NAME": "push"}):
            with self.subTest(push_env):
                code, out, err = generator(root, "--check", env=push_env)
                self.assertEqual(code, 1, out + err)
                self.assertIn("docs/records.md", out + err)

    def test_b9_a_problem_is_red_on_a_pull_request_too(self):
        # Only a stale page is waived. A history marker, an empty record or an unreadable file fails everywhere:
        # the merge refuses to write over a problem, so waiting for it would stop the merge late.
        root = self.published()
        put(root, "decisions/old.md", old_decision("Superseded: x."))
        put(root, "debts/empty.md", "\n")
        code, out, err = generator(root, "--check", env={"GITHUB_BASE_REF": "main"})
        self.assertEqual(code, 1, out + err)
        self.assertIn("decisions/old.md:7", out + err)
        self.assertIn("debts/empty.md", out + err)

    def test_b10_the_catalog_page_is_red_when_stale_on_a_pull_request_or_missing_unless_listed(self):
        # The pull request waiver covers the records page only, so a stale catalog stays red on a pull request.
        root = self.published()
        put(root, "hooks/ok.py", '"""Does another thing now."""\nprint("ok")\n')
        code, out, err = generator(root, "--check", env={"GITHUB_BASE_REF": "main"})
        self.assertEqual(code, 1, out + err)
        self.assertIn("docs/catalog.md", out + err)
        self.assertNotIn("docs/records.md", out + err)
        # A missing catalog is red on every kind of run, since no waiver covers it, unless the tracked .gitignore lists it.
        for name, env in self.ANY_RUN:
            with self.subTest("not listed, " + name):
                root = self.published()
                os.remove(os.path.join(root, "docs", "catalog.md"))
                code, out, err = generator(root, "--check", env=env)
                self.assertEqual(code, 1, "an unlisted missing catalog page is not red on %s:\n%s%s" % (name, out, err))
                self.assertIn("docs/catalog.md", out + err, name)
            with self.subTest("a tracked .gitignore lists only the records page, and a commit deletes the catalog, " + name):
                root = self.listed_tree("docs/records.md\n")
                fixture_git(root, "rm", "-q", "docs/catalog.md")
                fixture_git(root, "commit", "-q", "--no-verify", "-m", "catalog deleted")
                code, out, err = generator(root, "--check", env=env)
                self.assertEqual(code, 1, "a catalog page that a commit deletes is not red on %s:\n%s%s" % (name, out, err))
                self.assertIn("docs/catalog.md", out + err, name)
            with self.subTest("listed, " + name):
                root = self.listed_tree("docs/catalog.md\n")
                os.remove(os.path.join(root, "docs", "catalog.md"))
                code, out, err = generator(root, "--check", env=env)
                self.assertEqual(code, 0, "a listed missing catalog page is red on %s:\n%s%s" % (name, out, err))
                self.assertEqual(out + err, "", "a listed missing catalog page prints on %s: %s" % (name, out + err))

    # A dispatched run of a lane branch waives the records page as a pull request run does. A lane cannot
    # commit the page (the guard records-page refuses it), so its run would be red for a page only the merge writes.
    def test_b11_on_a_dispatched_lane_run_a_stale_page_is_not_red(self):
        for branch in LANE_RUNS:
            with self.subTest(branch):
                root = self.published()
                put(root, "debts/new-gap.md", DEBT.replace("Gap one", "New gap"))
                code, out, err = generator(root, "--check", env=dispatched(branch))
                self.assertEqual(code, 0, "a stale page is red on a dispatched run of %s:\n%s%s" % (branch, out, err))
                self.assertEqual(out + err, "", "a waived run prints nothing: %s" % branch)

    def test_b12_on_a_dispatched_lane_run_a_missing_records_page_is_not_red(self):
        for branch in LANE_RUNS:
            with self.subTest(branch):
                root = self.published()
                self.records_text(root)  # a failure, not an error, while the page is not written
                os.remove(os.path.join(root, "docs", "records.md"))
                code, out, err = generator(root, "--check", env=dispatched(branch))
                self.assertEqual(code, 0, "a missing page is red on a dispatched run of %s:\n%s%s" % (branch, out, err))
                self.assertEqual(out + err, "", "a waived run prints nothing: %s" % branch)

    def test_b13_on_a_dispatch_of_main_a_stale_page_is_red(self):
        # main is the default branch, so the signal that a merge left it stale holds on a dispatch of main too.
        root = self.published()
        put(root, "debts/new-gap.md", DEBT.replace("Gap one", "New gap"))
        code, out, err = generator(root, "--check", env=dispatched("main"))
        self.assertEqual(code, 1, out + err)
        self.assertIn("docs/records.md", out + err)

    def test_b14_a_problem_is_red_on_a_dispatched_lane_run(self):
        # Only a stale page is waived, as b9 pins for a pull request run.
        root = self.published()
        put(root, "decisions/old.md", old_decision("Superseded: x."))
        put(root, "debts/empty.md", "\n")
        code, out, err = generator(root, "--check", env=dispatched("fix/main"))
        self.assertEqual(code, 1, out + err)
        self.assertIn("decisions/old.md:7", out + err)
        self.assertIn("debts/empty.md", out + err)

    def test_b15_on_a_dispatched_lane_run_the_catalog_page_stays_red_while_the_records_page_is_waived(self):
        # The waiver covers the records page only, as b10 pins for a pull request run. Here both pages are stale.
        root = self.published()
        put(root, "debts/new-gap.md", DEBT.replace("Gap one", "New gap"))
        put(root, "hooks/ok.py", '"""Does another thing now."""\nprint("ok")\n')
        code, out, err = generator(root, "--check", env=dispatched("retire-run-records-waiver"))
        self.assertEqual(code, 1, out + err)
        self.assertIn("docs/catalog.md", out + err)
        self.assertNotIn("docs/records.md", out + err)

    def test_b16_a_run_that_is_not_a_lane_dispatch_is_red_on_a_stale_page(self):
        for name, env in NOT_A_LANE_RUNS:
            with self.subTest(name):
                root = self.published()
                put(root, "debts/new-gap.md", DEBT.replace("Gap one", "New gap"))
                code, out, err = generator(root, "--check", env=env)
                self.assertEqual(code, 1, "a stale page is waived on %s:\n%s%s" % (name, out, err))
                self.assertIn("docs/records.md", out + err, name)

    # A page is missing, and so passes, only when a tracked root .gitignore lists it by an exact line. Any other page on
    # disk is read: a tracked one is stale when it differs, listed or not, and an untracked one is read too.
    def test_b17_a_page_is_missing_only_when_a_tracked_gitignore_line_lists_it_and_a_tracked_one_is_stale(self):
        # A tracked page that the tracked .gitignore lists is red whether it is stale or current: a forced add puts it back on main.
        for name, ignore, forced, stale in (("tracked, and stale", None, False, True),
                                            ("tracked though .gitignore lists it, and stale", "docs/records.md\n", True, True),
                                            ("tracked though .gitignore lists it, and current", "docs/records.md\n", True, False)):
            with self.subTest(name):
                root = self.published()
                if ignore is not None:
                    put(root, ".gitignore", ignore)
                fixture_git(root, "init", "-q")
                if forced:
                    fixture_git(root, "add", "-f", "docs/records.md")
                fixture_git(root, "add", "-A")
                fixture_git(root, "commit", "-q", "--no-verify", "-m", "pages")
                if stale:
                    put(root, "debts/new-gap.md", DEBT.replace("Gap one", "New gap"))  # the page on disk is now stale
                self.check_exit(root, name, 1)
        # On every kind of run, the pull request runs included: the waiver of a stale page there does not reach a tracked page
        # that the tracked .gitignore lists, and the line names the remedy.
        root = self.published()
        put(root, ".gitignore", "docs/records.md\n")
        fixture_git(root, "init", "-q")
        fixture_git(root, "add", "-f", "docs/records.md")
        fixture_git(root, "add", "-A")
        fixture_git(root, "commit", "-q", "--no-verify", "-m", "pages")
        for name, env in self.ANY_RUN:
            with self.subTest("current, tracked, and listed, " + name):
                code, out, err = generator(root, "--check", env=env)
                self.assertEqual(code, 1, "a tracked page that .gitignore lists, and that is current, is not red on %s:\n%s%s" % (name, out, err))
                self.assertIn("git rm docs/records.md", out + err, name)
        # Untracked and on disk, stale: only a tracked .gitignore line that names the page makes it missing.
        for name, kwargs, want in (
                ("listed by a tracked .gitignore, and untracked", {"gitignore": "docs/records.md\n"}, 0),
                ("untracked and not ignored", {}, 1),
                ("listed by a .gitignore that is not tracked", {"gitignore": "docs/records.md\n", "commit_gitignore": False}, 1),
                ("listed only by .git/info/exclude", {"exclude": "docs/records.md\n"}, 1),
                ("a pattern line that matches it", {"gitignore": "docs/*.md\n"}, 1),
                ("a nested docs/.gitignore that lists it", {"nested": "records.md\n"}, 1),
                ("listed, then cancelled by a ! line", {"gitignore": "docs/records.md\n!docs/records.md\n"}, 1),
                ("named in a comment line", {"gitignore": "# docs/records.md\n"}, 1)):
            with self.subTest(name):
                self.check_exit(self.untracked_tree(**kwargs), name, want)
        # Outside git no .gitignore is tracked, so a listed page is judged as before: missing is red, present is read.
        for name, remove in (("outside git, listed, and missing", True), ("outside git, listed, and present and stale", False)):
            with self.subTest(name):
                root = self.published()
                put(root, ".gitignore", "docs/records.md\n")
                if remove:
                    os.remove(os.path.join(root, "docs", "records.md"))
                else:
                    put(root, "debts/new-gap.md", DEBT.replace("Gap one", "New gap"))
                self.check_exit(root, name, 1)
        # The exact line passes with a leading slash, with CRLF, and with trailing spaces, as git reads each of them.
        for name, text in (("a leading slash", "/docs/records.md\n"), ("CRLF", "docs/records.md\r\n"),
                           ("trailing spaces", "docs/records.md   \n")):
            with self.subTest(name):
                root = self.listed_tree(text)
                os.remove(os.path.join(root, "docs", "records.md"))
                self.check_exit(root, name, 0)


NOT_HISTORY = [
    ("mid-sentence no longer", "# Old thing", "The guard no longer crashes when the key is missing."),
    ("superseded runs of a CI job", "# Old thing", "`concurrency` cancels superseded runs on pull requests only."),
    ("a PR closes as superseded", "# Old thing", "The old PR closes as superseded."),
    ("a heading that holds the phrase", "# Repeal: prose above the report no longer needs a question", "The repeal is plain."),
    ("a rule id in a comment", "# Old thing", "<!-- rule:speak-rewrite-superseded-in-place -->"),
    ("inline code opens the line", "# Old thing", "`Superseded` is a label this check refuses."),
    ("a wrapped continuation line", "# Old thing", "The guard stops the run when the\nno longer needed flag is set."),
    ("the rule's own words on a wrapped line", "# Old thing", "Rewrite\nsuperseded text in place. Keep only what is true now."),
    ("a fence", "# Old thing", "```\nSuperseded: x\nno longer\nOld ruling: y\n```"),
    ("a tilde fence", "# Old thing", "~~~\nPreviously: x\n~~~"),
    ("a fence of three inside a fence of four", "# Old thing", "````\n```\nPreviously: still inside the outer fence\n```\n````"),
    ("was: in inline code", "# Old thing", "The marker `was:` opens old text."),
    ("was: in a fence", "# Old thing", "```\nThe old wording was: x\n```"),
]

# Each body ends in a line that must fail, whatever text comes before it.
AFTER_TRAPS = [
    ("a fence with a comment opener and quotes", "```\n<!-- not closed\nit's \"quoted\n```\n\nSuperseded: caught after the fence."),
    ("a comment opener in inline code", "Write `<!--` to open a comment.\n\nPreviously: caught after the code span."),
    ("lone quotes in text", "The word \"ruling is open and it's not closed.\n\nOverruled: caught after the quotes."),
    ("a fence of four around a fence of three", "````\n```\ninner\n```\n````\n\nOld ruling: caught after the outer fence."),
    ("a tilde fence", "~~~\nx\n~~~\n\nSuperseded: caught after the tilde fence."),
]

HISTORY_LINES = [
    "## Superseded", "## Old ruling", "### Previously, the guard allowed it", "## Overruled on 2026-10-01",
    "## Was: allow it", "## No longer in force",
    "Superseded by the floor rule.", "Overruled on 2026-10-01 by the owner.", "Previously the guard allowed it.",
    "Old ruling: allow it.", "was: allow it.", "No longer in force: allow it.", "superseded by the floor rule.",
    "OLD RULING: allow it.",
    "- Superseded: allow it.", "* Overruled by the floor.", "1. Previously allowed.", "  - was: allow it.",
    "**Old ruling:** allow it.", "_Previously_ the guard allowed it.", "- **Superseded.** Allow it.",
    "The old wording was: allow it.", "Some text; the old rule was: allow it.",
]


class RecordsHistory(Tree):
    def assert_history(self, spec, where):
        code, out, err = generator(self.tree(spec), "--check")
        self.assertEqual(code, 1, out + err)
        self.assertNotIn("Traceback", out + err)
        self.assertRegex(out + err, re.escape(where) + r"(?!\d)")

    def test_c1_a_marker_that_opens_a_heading_or_a_block_fails_with_file_and_line(self):
        for line in HISTORY_LINES:
            with self.subTest(line):
                self.assert_history(with_records({"decisions/old.md": old_decision(line)}), "decisions/old.md:7")

    def test_c2_every_record_folder_and_claude_md_is_read(self):
        cases = [
            ("plans/old.md", "# Plan\n\n## Old ruling\n\nText.\n", "## Old ruling"),
            ("debts/old.md", DEBT + "\nPreviously: the check ran.\n", "Previously: the check ran."),
            ("CLAUDE.md", RULES + "\nOverruled: the old rule text.\n", "Overruled: the old rule text."),
        ]
        for rel, text, line in cases:
            with self.subTest(rel):
                self.assert_history(with_records({rel: text}), "%s:%d" % (rel, line_of(text, line)))

    def test_c3_the_failure_names_every_offender(self):
        spec = with_records({"decisions/a.md": old_decision("Superseded: a."), "decisions/b.md": old_decision("Overruled: b.")})
        code, out, err = generator(self.tree(spec), "--check")
        self.assertEqual(code, 1, out + err)
        self.assertIn("decisions/a.md:7", out + err)
        self.assertIn("decisions/b.md:7", out + err)
        self.assertGreaterEqual(len([ln for ln in (out + err).splitlines() if ".md:" in ln]), 2, out + err)

    def test_c4_the_page_is_not_written_while_a_problem_stands(self):
        root = self.tree(with_records({"decisions/old.md": old_decision("Superseded: x.")}))
        code, out, err = generator(root)
        self.assertEqual(code, 1, out + err)
        self.assertIn("decisions/old.md:7", out + err)
        self.assertFalse(os.path.exists(os.path.join(root, "docs", "records.md")), "a page was written over a problem")

    def test_c5_prose_and_code_that_only_use_the_words_do_not_fail(self):
        # Each case also needs its record on the page, so a generator that is silent for all input fails here.
        for name, title, body in NOT_HISTORY:
            with self.subTest(name):
                root = self.tree(with_records({"decisions/old.md": old_decision(body, title)}))
                self.publish(root)
                self.assertEqual(generator(root, "--check"), (0, "", ""))
                self.assertIn("old", listed(records_rows(self.records_text(root)))["Unsorted decisions"])

    def test_c6_a_trap_before_the_marker_does_not_hide_it_or_its_line_number(self):
        for name, body in AFTER_TRAPS:
            with self.subTest(name):
                text = old_decision(body)
                last = body.split("\n")[-1]
                self.assert_history(with_records({"decisions/old.md": text}), "decisions/old.md:%d" % line_of(text, last))

    def test_c7_crlf_and_a_bom_do_not_move_the_line_number(self):
        text = "﻿" + old_decision("Previously: the guard allowed it.").replace("\n", "\r\n")
        self.assert_history(with_records({"decisions/old.md": text}), "decisions/old.md:7")

    def test_c10_was_colon_fails_on_a_wrapped_line_too(self):
        text = old_decision("The old rule text goes\nhere, and was: allow it.\nThen more.")
        self.assert_history(with_records({"decisions/old.md": text}),
                            "decisions/old.md:%d" % line_of(text, "here, and was: allow it."))

    def test_c11_history_hidden_in_a_comment_fails_when_it_opens_a_block(self):
        text = old_decision("<!--\n\nSuperseded: hidden old text.\n\n-->")
        self.assert_history(with_records({"decisions/old.md": text}),
                            "decisions/old.md:%d" % line_of(text, "Superseded: hidden old text."))

    def test_c8_a_debt_what_may_say_no_longer(self):
        cases = [
            ("opens its text", "- **What.** No longer checks X. The gap is real.\n", "No longer checks X."),
            ("wraps", "- **What.** The check is wrong when the file\n  no longer exists. A second sentence.\n",
             "The check is wrong when the file no longer exists."),
        ]
        for name, what, gist in cases:
            with self.subTest(name):
                debt = "# Gap\n\n%s- **Where.** `lint/x.py`.\n- **Decision.** none\n- **Retire.** Cover it.\n" % what
                root = self.tree(with_records({"debts/gap-one.md": debt}))
                self.publish(root)
                self.assertEqual(generator(root, "--check"), (0, "", ""))
                rows = records_rows(self.records_text(root))
                self.assertEqual({r["slug"]: r["gist"] for r in rows if r["section"] == "Debts"}["gap-one"], gist)

    def test_c9_the_wording_of_a_real_rule_passes_in_claude_md(self):
        claude = RULES + ("\n**Speak plainly.** Rewrite\nsuperseded text in place. Keep only what is true now."
                          "<!-- rule:speak-rewrite-superseded-in-place -->\n"
                          "Remove the file when the raise is no longer needed.<!-- rule:roles-remove-override-file -->\n")
        root = self.tree(with_records({"CLAUDE.md": claude}))
        self.publish(root)
        self.assertEqual(generator(root, "--check"), (0, "", ""))
        gists = {r["slug"]: r["gist"] for r in records_rows(self.records_text(root)) if r["section"] == "Mandates"}
        self.assertEqual(gists["speak-rewrite-superseded-in-place"], "Rewrite superseded text in place.")
        self.assertEqual(gists["roles-remove-override-file"], "Remove the file when the raise is no longer needed.")

    def test_c12_words_that_only_look_like_a_marker_do_not_fail(self):
        # None of the prose lines below is overruled text. The control line must still fail the check,
        # so a detector gone silent cannot pass this case.
        for line in ["The flag was: on.", "No longer used: the old flag.", "Previously-run tests stay green."]:
            with self.subTest(line):
                root = self.tree(with_records({"decisions/old.md": old_decision(line)}))
                self.publish(root)
                self.assertEqual(generator(root, "--check"), (0, "", ""))
                self.assertIn("old", listed(records_rows(self.records_text(root)))["Unsorted decisions"])
        self.assert_history(with_records({"decisions/old.md": old_decision("Old ruling: allow it.")}), "decisions/old.md:7")

    def test_c13_only_in_force_opens_a_no_longer_marker(self):
        # "No longer" marks overruled text only as "No longer in force". The first three lines are not
        # markers. The fourth is a bare "No longer".
        for line in ["No longer holds: the rule.", "No longer applies: the flag.", "No longer valid: the flag.", "No longer checks the flag."]:
            with self.subTest(line):
                root = self.tree(with_records({"decisions/old.md": old_decision(line)}))
                self.publish(root)
                self.assertEqual(generator(root, "--check"), (0, "", ""))
                self.assertIn("old", listed(records_rows(self.records_text(root)))["Unsorted decisions"])
        self.assert_history(with_records({"decisions/old.md": old_decision("No longer in force: the flag.")}), "decisions/old.md:7")

    def test_c14_limit_old_before_was_colon_flags_as_pinned(self):
        # NAMED LIMIT, pinned as the current behaviour. The "old" rule flags "was:" when "old" comes earlier in the same
        # block, so it cannot tell a description from overruled text. Contrast c12: "The flag was: on." has no "old" and
        # passes. Debt: a record in the debt store is still owed (debts/ is not a test path). A change here is a rule change.
        self.assert_history(with_records({"decisions/old.md": old_decision("The old flag was: on.")}), "decisions/old.md:7")


class OtherRepos(Tree):
    """A repo that is not this one: no hooks, mods or skills, so no catalog. It runs the same generator."""

    def write(self, root, elsewhere, *args):
        return generator(root, *args, cwd=elsewhere, flag_root=True)

    def test_d1_a_repo_with_only_decisions_and_debts_gets_only_its_records_page(self):
        root, elsewhere = self.tree(lean()), self.tree({})
        code, out, err = self.write(root, elsewhere)
        self.assertEqual(code, 0, out + err)
        self.assertNotIn("settings.json", out + err)
        self.assertNotIn("cannot read", out + err)
        path = os.path.join(root, "docs", "records.md")
        self.assertTrue(os.path.exists(path), "docs/records.md was not written")
        self.assertFalse(os.path.exists(os.path.join(root, "docs", "catalog.md")), "a catalog was written for a repo with no catalog part")
        self.assertEqual(os.listdir(elsewhere), [], "the root came from the working folder, not from --root")
        page = read(path)
        self.assertEqual([h for h in re.findall(r"^## (.+?)\s*$", page, re.M) if h in SECTIONS],
                         ["Rulings", "Build designs", "Unsorted decisions", "Debts"])
        self.assertEqual(listed(records_rows(page)), {
            "Rulings": ["ruled"], "Build designs": ["built"], "Unsorted decisions": ["loose"], "Debts": ["gap-one"]})

    def test_d2_the_check_needs_no_catalog_and_goes_red_on_a_stale_page(self):
        root, elsewhere = self.tree(lean()), self.tree({})
        code, out, err = self.write(root, elsewhere)
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.write(root, elsewhere, "--check"), (0, "", ""))
        put(root, "debts/new-gap.md", DEBT.replace("Gap one", "New gap"))
        code, out, err = self.write(root, elsewhere, "--check")
        self.assertEqual(code, 1, out + err)
        self.assertIn("docs/records.md", out + err)

    def test_d3_the_environment_variable_and_the_flag_write_the_same_page(self):
        by_env, by_flag, elsewhere = self.tree(lean()), self.tree(lean()), self.tree({})
        self.publish(by_env)
        code, out, err = self.write(by_flag, elsewhere)
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.records_text(by_env), self.records_text(by_flag))

    def test_d4_a_repo_with_a_catalog_part_and_no_settings_json_is_still_exit_2(self):
        spec = lean({"hooks/ok.py": '"""Does one thing."""\n'})
        code, out, err = generator(self.tree(spec))
        self.assertEqual(code, 2, out + err)
        self.assertIn("settings.json", out + err)


    def test_d5_a_repo_with_no_records_gets_no_page(self):
        # The merge tool runs the generator on every repo it merges, so a repo with no records must stay as it is.
        for name, spec in (("nothing", {"README.md": "# A repo\n"}), ("only a folder readme", {"debts/README.md": "# Debts\n"})):
            with self.subTest(name):
                root, elsewhere = self.tree(spec), self.tree({})
                before = sorted(os.listdir(root))
                code, out, err = self.write(root, elsewhere)
                self.assertEqual(code, 0, out + err)
                self.assertEqual(sorted(os.listdir(root)), before, "a page was written for a repo with no records")
                self.assertEqual(self.write(root, elsewhere, "--check"), (0, "", ""))


@unittest.skipIf(pull_request_run(), "the merge rebuilds the records page, so a waived run (a pull request or a dispatched lane) need not carry a fresh one")
class RealRecords(unittest.TestCase):
    """The generator's records page against the real records. Skipped on a waived run, the same test as the records waiver
    (pull_request_run); run on a laptop, on a dispatch of main and on a push to main."""

    def rows(self):
        path = real_page(RECORDS_PAGE)
        if not os.path.exists(path):
            self.fail("lint/hook_catalog.py --out wrote no %s" % RECORDS_PAGE)
        return records_rows(read(path))

    def test_r10_every_record_file_has_one_row_and_a_link_that_resolves(self):
        rows = self.rows()
        folders = (("docs/decisions", ("Rulings", "Build designs", "Unsorted decisions")), ("docs/debts", ("Debts",)),
                   ("docs/plans", ("Plans",)))
        problems = []
        for folder, sections in folders:
            # docs/debts/notes.md is the notes tier, no record: a row for it is an extra.
            # Compared by path: a docs/decisions/notes.md is still a record and needs its row.
            names = sorted(f[:-3] for f in os.listdir(os.path.join(ROOT, *folder.split("/")))
                           if f.endswith(".md") and f != "README.md" and "%s/%s" % (folder, f) != "docs/debts/notes.md")
            self.assertTrue(names, "no record in %s, so the scan proves nothing" % folder)
            got = sorted(r["slug"] for r in rows if r["section"] in sections)
            if got != names:
                problems.append("%s: missing %s, extra or twice %s" % (
                    folder, sorted(set(names) - set(got)), sorted(s for s in set(got) if got.count(s) > 1 or s not in names)))
        for r in rows:
            target = os.path.normpath(os.path.join(ROOT, "docs", *r["link"].split("/"))) if r["link"] else ""
            if not target or not os.path.isfile(target):
                problems.append("%s %s: link %r does not resolve" % (r["section"], r["slug"], r["link"]))
        self.assertFalse(problems, "\n".join(problems))

    def test_r11_every_rule_marker_in_claude_md_has_one_mandate_row_in_order(self):
        ids = []
        for line in unfenced_lines(read(os.path.join(ROOT, "CLAUDE.md"))):
            ids += [i for i in RULE_MARK.findall(line) if i not in ids]
        self.assertTrue(ids, "no rule marker in CLAUDE.md, so the scan proves nothing")
        self.assertEqual([r["slug"] for r in self.rows() if r["section"] == "Mandates"], ids)

    def test_r12_every_gist_is_filled_in(self):
        problems = []
        for r in self.rows():
            # Markdown noise: a heading, table or quote mark, a list marker, or (a mandate) its bold lead label.
            noise = re.match(r"(#|\||>|[-*+]\s)", r["gist"]) or (r["section"] == "Mandates" and r["gist"].startswith("**"))
            if not r["gist"].strip() or noise:
                problems.append("%s %s: gist %r" % (r["section"], r["slug"], r["gist"]))
        self.assertFalse(problems, "\n".join(problems))

    def test_r13_the_real_kind_lines_decide_the_group(self):
        # A record may fence an example of both kinds (the FENCED_KINDS fixture); only its unfenced Kind lines decide the group.
        got = {r["slug"]: r["section"] for r in self.rows() if r["section"] in ("Rulings", "Build designs", "Unsorted decisions")}
        problems = []
        for name in sorted(os.listdir(os.path.join(ROOT, "docs", "decisions"))):
            if not name.endswith(".md"):
                continue
            kinds = {m.group(1) for m in map(KIND_LINE.match, unfenced_lines(read(os.path.join(ROOT, "docs", "decisions", name)))) if m}
            want = {frozenset(["process"]): "Rulings", frozenset(["build"]): "Build designs", frozenset(): "Unsorted decisions"}.get(frozenset(kinds))
            if want and got.get(name[:-3]) != want:
                problems.append("%s: listed under %r, want %r" % (name, got.get(name[:-3]), want))
        self.assertIn("rulings-declare-kind", got, "rulings-declare-kind is not listed")
        self.assertFalse(problems, "\n".join(problems))


class Helpers(unittest.TestCase):
    def test_u1_escaped_pipe_in_a_code_span_stays_in_its_cell(self):
        self.assertEqual(split_cells("| `Bash\\|PowerShell` | x |"), ["`Bash|PowerShell`", "x"])

    def test_u5_records_rows_reads_each_section_and_unescapes_a_pipe(self):
        text = ("# Records\n\n## Debts\n\n| Slug | Gist | Link |\n|---|---|---|\n"
                "| `a-b` | One \\| two. | [a-b](../debts/a-b.md) |\n\n"
                "## Plans\n\n| Slug | Gist | Link |\n|---|---|---|\n| `p` | Plan. | [p](../plans/p.md) |\n")
        self.assertEqual(records_rows(text), [
            {"section": "Debts", "slug": "a-b", "gist": "One | two.", "link": "../debts/a-b.md"},
            {"section": "Plans", "slug": "p", "gist": "Plan.", "link": "../plans/p.md"}])

    def test_u6_unfenced_lines_closes_a_fence_only_on_its_own_kind(self):
        text = "a\n````\n```\nb\n```\n````\nc\n~~~\nd\n~~~\ne\n```text\nf\n```\n"
        self.assertEqual(list(unfenced_lines(text)), ["a", "c", "e", ""])

    def test_u7_line_of_counts_from_one(self):
        self.assertEqual(line_of("a\n\nb\nb\n", "b"), 3)

    def test_u8_the_waiver_reads_a_dispatched_lane_run_and_not_a_dispatch_of_main(self):
        # The waiver in --check and the skip of RealRecords read this one function. Each probe clears the
        # runner's variables and sets only the ones it names, and the scope is asserted before the call (P7).
        clean = {k: v for k, v in os.environ.items() if k not in RUN_ENV}
        probes = [("no environment: a laptop run", {}, False),
                  ("a pull request run", {"GITHUB_BASE_REF": "main"}, True),
                  ("a dispatch of main", dispatched("main"), False)]
        probes += [("a dispatch of lane %s" % branch, dispatched(branch), True) for branch in LANE_RUNS]
        probes += [("not a lane run: %s" % name, env, False) for name, env in NOT_A_LANE_RUNS]
        for name, env, want in probes:
            with self.subTest(name), mock.patch.dict(os.environ, {**clean, **env}, clear=True):
                self.assertEqual({k for k in RUN_ENV if k in os.environ}, set(env), "the fixture: only the probe's variables are set")
                self.assertEqual(pull_request_run(), want, name)

    def test_the_guards_records_header_opens_the_generated_intro(self):
        """hooks/guard_merge.py copies the first line of RECORDS_INTRO as RECORDS_HEADER. If the intro title changes
        and the copy does not, the guard stops matching the page and lets each lane commit of it pass."""
        hooks = os.path.join(ROOT, "hooks")
        sys.path.insert(0, hooks)
        try:
            from guard_merge import RECORDS_HEADER
        finally:
            sys.path.remove(hooks)
        from hook_catalog import RECORDS_INTRO
        self.assertTrue(RECORDS_HEADER.strip(), "RECORDS_HEADER is empty")
        self.assertTrue(RECORDS_INTRO.startswith(RECORDS_HEADER), (RECORDS_HEADER, RECORDS_INTRO[:40]))


# ---- the cell cap: a long description cell is cut and ends in an ellipsis ---------------------
# Decision catalog-cells-never-cut: the cap sits above the longest current cell, so no cell loses text.
# A cap stays only as a ceiling for growth. Sources (SKILL.md, plugin.json, the judge prompts in settings.json)
# are never edited. The cap is one named constant in lint/hook_catalog.py, CELL_CAP. The cases import it,
# so a new value moves every case with it. No case copies the number.

ELLIPSIS = "…"
PROSE = "alpha beta gamma delta "
JUDGE_KEY = "Judge this AskUserQuestion call: $ARGUMENTS"


def cell_cap():
    """CELL_CAP from the generator. A missing name fails the case by its name."""
    try:
        from hook_catalog import CELL_CAP
    except ImportError as err:
        raise AssertionError("lint/hook_catalog.py has no CELL_CAP, the one named cap on a description cell: %s" % err)
    return CELL_CAP


def prose(n):
    """Plain prose of exactly n characters that ends in a letter, so flattening it keeps its length."""
    text = (PROSE * (n // len(PROSE) + 2))[:n]
    return text[:-1] + "e" if text.endswith(" ") else text


def filler(n):
    """A judge body of at least n characters."""
    sentence = "Check each question and option against the brief it cites. "
    return sentence * (n // len(sentence) + 1)


def what_of(out, key):
    """The What it does cell of the row keyed key in a rendered page, pipes unescaped."""
    return row_for(page_rows(out), key)["What it does"]


class CellCap(Tree):
    """A description cell longer than CELL_CAP is cut to at most CELL_CAP characters and ends in an ellipsis.
    The cut keeps the start of the source, never splits a backtick span, and leaves every row its cells."""

    def render(self, tree_files):
        code, out, err = generator(self.tree(tree_files), "--print")
        self.assertEqual(code, 0, out + err)
        return out

    def render_skill(self, text):
        return self.render(files(extra={"skills/alpha/SKILL.md": skill_md("description: " + text)}))

    def assert_cut(self, cell, source, floor=True):
        """The cell ends in the ellipsis, keeps the start of the source, and fits the cap. floor=False when the
        cut must fall before a span longer than the cap, so the cell may be short."""
        self.assertTrue(cell.endswith(ELLIPSIS), "not cut: %d chars, and no ellipsis at the end" % len(cell))
        self.assertTrue(" ".join(source.split()).startswith(cell[:-1]), "the cut rewords the source: %r" % cell)
        cap = cell_cap()
        self.assertLessEqual(len(cell), cap, "%d chars, over the cap of %d" % (len(cell), cap))
        if floor:
            self.assertGreater(len(cell), cap // 2, "the cut keeps too little: %d chars at a cap of %d" % (len(cell), cap))

    def assert_span_cut(self, out, key, source, floor=True):
        """A cut that would split a backtick span falls before the span: the cell has no backtick, and the row keeps its cells."""
        cell = what_of(out, key)
        self.assert_cut(cell, source, floor)
        self.assertNotIn("`", cell, "the cut keeps or opens a backtick span: %r" % cell[-30:])
        rows = [line for line in out.split("\n") if line.startswith("| `%s`" % key)]
        self.assertEqual(len(rows), 1, out)
        self.assertEqual(len(split_cells(rows[0])), len(COLUMNS), "the cut leaves an unbalanced pipe: " + rows[0])

    def test_e1_the_cap_is_one_named_positive_integer_in_the_generator(self):
        cap = cell_cap()
        self.assertIsInstance(cap, int)
        self.assertGreater(cap, 0)

    def test_e2_a_skill_description_over_the_cap_is_cut_and_ends_in_an_ellipsis(self):
        text = prose(2 * cell_cap())
        self.assert_cut(what_of(self.render_skill(text), "skills/alpha"), text)

    def test_e3_a_mod_description_over_the_cap_is_cut(self):
        text = prose(2 * cell_cap())
        out = self.render(files(plugins={"tw@claude-settings": True}, extra={
            "mods/tw/.claude-plugin/plugin.json": json.dumps({"description": text}),
            "mods/tw/SOURCE.md": "repo and commit go here\n",
        }))
        self.assert_cut(what_of(out, "mods/tw"), text)

    def test_e4_a_judge_prompt_over_the_cap_is_cut(self):
        body = filler(2 * cell_cap())
        prompt = JUDGE_KEY + "\n" + body + "Block only on a clear breach of the brief."
        out = self.render(files(hooks={"PreToolUse": [{"matcher": "AskUserQuestion", "hooks": [judge(prompt=prompt)]}]}))
        self.assert_cut(what_of(out, JUDGE_KEY), body)

    def test_e5_a_short_description_renders_unchanged(self):
        # Pins that a cell under the cap is never touched.
        self.assertEqual(what_of(self.render(files()), "skills/alpha"), "Use when testing alpha.")

    def test_e6_a_description_of_exactly_the_cap_is_unchanged_and_one_more_character_is_cut(self):
        cap = cell_cap()
        self.assertEqual(what_of(self.render_skill(prose(cap)), "skills/alpha"), prose(cap))
        cell = what_of(self.render_skill(prose(cap + 1)), "skills/alpha")
        self.assertTrue(cell.endswith(ELLIPSIS), "%d chars at the cap plus one: no ellipsis" % len(cell))
        self.assertLessEqual(len(cell), cap)

    def test_e7_a_span_longer_than_the_cap_is_cut_before_it(self):
        cap = cell_cap()
        text = "ab `x " + "c" * cap + " | " + "d" * 60 + "` " + PROSE * 20  # the span runs past the cap, with a space inside before it
        self.assert_span_cut(self.render_skill(text), "skills/alpha", text, floor=False)

    def test_e12_a_short_span_that_straddles_the_cap_is_cut_before_it(self):
        cap = cell_cap()
        text = prose(cap - 40) + " `" + "c" * 10 + " | " + "d" * 60 + "` " + PROSE * 20  # starts before the cap, ends after, with spaces inside before it
        self.assert_span_cut(self.render_skill(text), "skills/alpha", text)

    def test_e9_comment_openers_inside_a_code_span_at_the_cut_are_text_not_comments(self):
        # Scanner rule (building-scanner-respects-strings): #, // and /* inside a code span are text.
        cap = cell_cap()
        text = prose(cap - 25) + " `" + "x" * 10 + " // # /* opener " + "y" * 60 + "` " + PROSE * 20  # openers at the cap
        out = self.render(files(extra={"skills/alpha/SKILL.md": skill_md('description: "%s"' % text)}))
        self.assert_span_cut(out, "skills/alpha", text)

    def test_e10_a_lone_backtick_in_plain_text_does_not_stop_the_cut(self):
        cap = cell_cap()
        text = "Use when a lone ` sits early in plain text, then " + prose(cap * 3)
        cell = what_of(self.render_skill(text), "skills/alpha")
        self.assert_cut(cell, text)
        self.assertIn("a lone ` sits early", cell)

    def test_e11_a_code_span_that_a_folded_line_break_splits_is_one_span(self):
        # Scanner rule, the multi-line case: a folded frontmatter joins its two lines, so the span is one span.
        cap = cell_cap()
        lead = prose(cap - 100)
        folded = "description: >\n  " + lead + " `" + "c" * 60 + "\n  " + "d" * 60 + "` " + PROSE * 20
        source = lead + " `" + "c" * 60 + " " + "d" * 60 + "` " + PROSE * 20
        out = self.render(files(extra={"skills/alpha/SKILL.md": skill_md(folded)}))
        self.assert_span_cut(out, "skills/alpha", source)


class RealCellCap(unittest.TestCase):
    def test_e8_every_description_cell_of_the_committed_page_is_at_or_under_the_cap(self):
        path = real_page(PAGE)
        if not os.path.exists(path):
            self.fail("lint/hook_catalog.py --out wrote no %s" % PAGE)
        rows = page_rows(read(path))
        self.assertTrue(rows, "no catalog rows, so the scan proves nothing")
        cap = cell_cap()
        over = ["%s %d chars" % (r["Key"], len(r["What it does"])) for r in rows if len(r["What it does"]) > cap]
        self.assertFalse(over, "over the cap of %d: %s" % (cap, "; ".join(over)))

    def test_e13_no_real_description_cell_is_cut(self):
        # Decision catalog-cells-never-cut: no cell loses text. Render the real repo at the cap and with
        # no cap; a row that differs was cut. The lists are zipped, never keyed: two judge rows share a key.
        import hook_catalog as gen
        saved = gen.CELL_CAP, gen.ROOT
        try:
            gen.ROOT = ROOT
            capped, problems = gen.render()
            gen.CELL_CAP = sys.maxsize
            full, more = gen.render()
        finally:
            gen.CELL_CAP, gen.ROOT = saved
        self.assertEqual(problems + more, [], "the real repo does not render")
        capped, full = page_rows(capped), page_rows(full)
        self.assertEqual(len(capped), len(full))
        self.assertTrue(full, "no catalog rows, so the scan proves nothing")
        cut = [(len(u["What it does"]), u["Key"]) for c, u in zip(capped, full) if c["What it does"] != u["What it does"]]
        self.assertFalse(cut, "%d cells cut at the cap of %d; the longest cell is %d chars, so the cap must be at least that: %s" % (
            len(cut), saved[0], max(len(u["What it does"]) for u in full), "; ".join("%s %d chars" % (k, n) for n, k in sorted(cut, reverse=True))))


# ---- the concept page: render_concept regenerates one block from the ruled store and the records -----------
# Contract (lint/hook_catalog.py): render_concept(page_text, repo_root, entries=None, steps=None). Only the block
# between the two markers is regenerated; every byte outside it stays. Each case passes entries and steps, so no
# case reads origin/roadmap. While the generator has no render_concept, ConceptPage.render returns "", and each
# case fails on the line or the bytes it claims, never on the missing name (P3).

CONCEPT_BEGIN = hook_catalog.CONCEPT_BEGIN  # the one home of the markers is the generator
CONCEPT_END = hook_catalog.CONCEPT_END
DASH = "—"
AT = "2026-11-20T09:00:00-06:00"
# A record's `## The ruling` bullets: each bold head gets one line, with the first date of its bullet. The body does not show.
MERGE_HEAD = "Merge alone or combine, by the situation"
MERGE_BODY = "a PR merges alone, or combines reviewed lanes when the situation calls for it."
MERGE_BULLET = "- **%s** Owner ruling, 2026-11-20: %s" % (MERGE_HEAD, MERGE_BODY)
GREEN_HEAD = "Gate the merge on green"
GREEN_BODY = "merge it only after the page is green."
GREEN_BULLET = "- **%s** Owner ruling, 2026-11-21: %s" % (GREEN_HEAD, GREEN_BODY)
PLAIN_SENTENCE = "Build notes say the table layout is final."
# A ruling section with no bold bullet gives one summary line from its first sentence. The first sentence holds a lone
# apostrophe and a mid-sentence "#"; the second sentence must not show.
SUMMARY_FIRST = "Owner ruling, 2026-11-20: don't gate the pilot on a # label."
SUMMARY_LATER = "Second sentence must not show."
LONG_SENTENCE = "Owner ruling, 2026-11-20: " + "pilot " * 40 + "end."  # 270 characters, so the 160 cut falls inside it
# A newer ruling is dated after AT, an older one before it. UNREAD is the supersedes_none reason of an unchecked entry.
NEWER_AT = "2026-11-21T09:00:00-06:00"
OLDER_AT = "2026-11-10T09:00:00-06:00"
UNREAD = "unread: triage has not read what this entry supersedes"


# The layout's extras file of a rolled-out repo, as this repo has one: its decisions folder is docs/decisions, the folder the
# decision check reads. A fixture with no extras file reads the legacy `decisions/` folder instead.
ROLLED_OUT_EXTRAS = '{"kinds": {}, "rolled-out": true}\n'


def concept_entry(entry_id, at, ruling, source="owner", quote=None, step=None, lands_in=None, status=None, supersedes=None,
                  supersedes_none=None):
    entry = {"id": entry_id, "at": at, "ruling": ruling, "source": source}
    if quote is not None:
        entry["quote"] = quote
    if step is not None:
        entry["step"] = step
    if lands_in is not None:
        entry["lands_in"] = lands_in
    if status is not None:
        entry["status"] = status
    if supersedes is not None:
        entry["supersedes"] = supersedes
    if supersedes_none is not None:
        entry["supersedes_none"] = supersedes_none
    return entry


def concept_page(members, purpose="Purpose: keep the merge pilot small.\n", block="STALE JUNK the regeneration must replace\n", tail=""):
    listed = "".join("- %s\n" % member for member in members)
    return "# Concept: merge pilot\n\n" + purpose + "\n## Members\n\n" + listed + "\n" + CONCEPT_BEGIN + "\n" + block + CONCEPT_END + "\n" + tail


def concept_line(who, when, quote, home, step=None, more=0, newer=None):
    """The generated line for a ruling whose quote holds no backtick: the quote is one code span, `"quote"`, so the
    STE lint masks it. A quote with a backtick takes the longer fence, which no case here builds through this helper.
    The line ends at its home, and takes `, step <id>` after it only when the ruling names a step. `more` is the number
    of quote lines after the first: ` (+N lines)` follows the span, and no line is cut silently. `newer` is the id of a
    newer ruling that supersedes this one: the line then ends with the pointer ` — newer ruling: <id>`."""
    count = " (+%d lines)" % more if more else ""
    tail = ", step %s" % step if step else ""
    return '- %s, %s: `"%s"`%s %s %s%s%s' % (who, when, quote, count, DASH, home, tail, newer_pointer(newer))


def concept_store_line(who, when, text, home, step=None, more=0, newer=None):
    """The generated line for a ruling with no `quote` key: its first ruling line, plain and unquoted, marked as the
    store's text. It ends at its home, with `, step <id>` after it when the ruling names a step. `more` is the number
    of source lines after the first: ` (+N lines)` follows the source label, before `, <at>`. `newer` ends the line
    with the pointer, as in concept_line."""
    label = who + (" (+%d lines)" % more if more else "")
    return "- %s, %s, store text: %s %s %s%s%s" % (label, when, text, DASH, home, ", step %s" % step if step else "", newer_pointer(newer))


def newer_pointer(newer):
    """The pointer that ends a ruling line whose newer ruling is `newer` (an id), or "" when there is none."""
    return " %s newer ruling: %s" % (DASH, newer) if newer else ""


def concept_decision(bullets=(), heading="## The ruling", sentence=PLAIN_SENTENCE):
    """A decision record: a Context section with no ruling bullet, then `heading` holding `sentence` and `bullets`,
    then a Next section."""
    return ("# Merge pilot decision\n\n## Context\n\nBackground only.\n\n" + heading + "\n\n" + sentence + "\n\n"
            + "".join(bullet + "\n\n" for bullet in bullets) + "## Next\n\nPlain notes.\n")


BACKTICK_RUN = re.compile(r"`+")


def code_spans(line):
    """(whole span, content) for each code span of one line, read as CommonMark reads one: a backtick run opens a span
    that the next run of the same length closes, and a run with no such closer is plain text. The content keeps its
    inner backticks, and loses one space from each end when both ends are spaces and it is not all spaces."""
    runs = list(BACKTICK_RUN.finditer(line))
    spans, k = [], 0
    while k < len(runs):
        size = len(runs[k].group(0))
        close = next((j for j in range(k + 1, len(runs)) if len(runs[j].group(0)) == size), None)
        if close is None:
            k += 1
            continue
        content = line[runs[k].end():runs[close].start()]
        if len(content) > 1 and content[0] == content[-1] == " " and content.strip(" "):
            content = content[1:-1]
        spans.append((line[runs[k].start():runs[close].end()], content))
        k = close + 1
    return spans


class ConceptPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.run_dir = _test_temp.run_folder()  # the shared home of the run folder; its sweep is proven in lint/test_test_temp.py

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.run_dir, ignore_errors=True)  # test-temp-standard: teardown removes the run folder

    def tree(self, files):
        root = tempfile.mkdtemp(prefix="concept_", dir=self.run_dir)
        for rel, text in files.items():
            put(root, rel, text)
        return root

    def render(self, page, entries=(), steps=None, files=None):
        """render_concept's text for `page`, or "" while the generator has no such name."""
        generate = getattr(hook_catalog, "render_concept", None)
        if generate is None:
            return ""
        return generate(page, self.tree(files or {}), entries=list(entries), steps=dict(steps or {}))

    def block(self, text):
        """The lines between the markers. A render without both markers fails here, by name."""
        self.assertTrue(CONCEPT_BEGIN in text and CONCEPT_END in text, "the render has no concept block (got %r)" % text[:60])
        return text[text.index(CONCEPT_BEGIN) + len(CONCEPT_BEGIN):text.index(CONCEPT_END)].splitlines()

    def generated(self, text):
        return [line for line in self.block(text) if line.startswith("- ")]

    def line_with(self, lines, text):
        hits = [line for line in lines if text in line]
        self.assertEqual(len(hits), 1, "want one line with %r, got %r" % (text, lines))
        return hits[0]

    def record_lines(self, lines, slug):
        """The lines that name record `slug`."""
        return [line for line in lines if slug in line]

    def record_render(self, text):
        """The generated lines of one record member, concept-decision, whose file holds `text`."""
        files = {"docs/decisions/concept-decision.md": text}
        return self.generated(self.render(concept_page(["record: concept-decision"]), files=files))

    def test_concept_line_is_who_when_quote_home_and_step(self):
        entry = concept_entry("r-built", AT, "Ship the pilot.", quote="Ship the pilot merge.", step="merge-pilot",
                              lands_in={"path": "docs/decisions/merge-pilot.md", "contains": "pilot"})
        out = self.render(concept_page(["ruling: r-built"]), [entry], {"merge-pilot": "done"})
        self.assertEqual(self.generated(out), [concept_line("owner", AT, "Ship the pilot merge.", "store r-built", step="merge-pilot")])

    def test_concept_open_step_keeps_its_step_id_and_names_no_state(self):
        entry = concept_entry("r-gate", AT, "Gate it.", quote="Gate the merge.", step="gate-step")
        out = self.render(concept_page(["ruling: r-gate"]), [entry], {"gate-step": "open"})
        self.assertEqual(self.generated(out), [concept_line("owner", AT, "Gate the merge.", "store r-gate", step="gate-step")])

    def test_concept_render_does_not_depend_on_step_status(self):
        entry = concept_entry("r-gate", AT, "Gate it.", quote="Gate the merge.", step="gate-step")
        page = concept_page(["ruling: r-gate"])
        done = self.render(page, [entry], {"gate-step": "done"})
        still_open = self.render(page, [entry], {"gate-step": "open"})
        self.assertEqual(done, still_open, "the render changed with the step status: done gave %r, open gave %r"
                         % (self.generated(done), self.generated(still_open)))

    def test_concept_ruling_with_no_step_ends_at_its_home(self):
        entry = concept_entry("r-none", AT, "Keep docs short.", quote="Keep the docs short.")
        out = self.render(concept_page(["ruling: r-none"]), [entry], {})
        self.assertEqual(self.generated(out), [concept_line("owner", AT, "Keep the docs short.", "store r-none")])

    def test_concept_quote_shows_its_first_line_and_a_count_of_the_rest(self):
        entry = concept_entry("r-lines", AT, "Ruling text.", quote="First quote line.\nSecond quote line, must not show.")
        out = self.render(concept_page(["ruling: r-lines"]), [entry])
        self.assertEqual(self.generated(out), [concept_line("owner", AT, "First quote line.", "store r-lines", more=1)])

    def test_concept_quote_count_gives_every_line_after_the_first(self):
        entry = concept_entry("r-three", AT, "Ruling text.", quote="Line A.\nLine B.\nLine C.")
        out = self.render(concept_page(["ruling: r-three"]), [entry])
        self.assertEqual(self.generated(out), [concept_line("owner", AT, "Line A.", "store r-three", more=2)])

    def test_concept_without_a_quote_is_store_text_on_a_plain_line(self):
        entry = concept_entry("r-plain", AT, "First ruling line.\nSecond ruling line, must not show.")
        out = self.render(concept_page(["ruling: r-plain"]), [entry])
        self.assertEqual(self.generated(out), [concept_store_line("owner", AT, "First ruling line.", "store r-plain")])

    def test_concept_without_a_quote_keeps_its_store_text_out_of_a_code_span(self):
        entry = concept_entry("r-bare", AT, "Bare ruling line.")
        line = self.line_with(self.generated(self.render(concept_page(["ruling: r-bare"]), [entry])), "Bare ruling line.")
        spans = [content for _whole, content in code_spans(line)]
        self.assertFalse([content for content in spans if "Bare ruling line." in content],
                         "the store text sits in a code span, so the reader sees a quote: %r" % line)

    def test_concept_owner_rulings_come_before_others_even_when_older(self):
        entries = [concept_entry("r-triage", "2026-11-22T09:00:00-06:00", "Gate the merge.", source="triage"),
                   concept_entry("r-owner", "2026-11-10T09:00:00-06:00", "Keep it small.", source="owner", quote="Keep it small.")]
        lines = self.generated(self.render(concept_page(["ruling: r-triage", "ruling: r-owner"]), entries))
        owner = self.line_with(lines, "Keep it small.")
        triage = self.line_with(lines, "Gate the merge.")
        self.assertLess(lines.index(owner), lines.index(triage), "the older quoted owner ruling should lead the newer unquoted one: %r" % lines)

    def test_concept_quoted_ruling_leads_a_newer_unquoted_one(self):
        entries = [concept_entry("r-relay", "2026-11-10T09:00:00-06:00", "Relay it.", source="Relay for the Owner", quote="Relay it."),
                   concept_entry("r-triage", "2026-11-22T09:00:00-06:00", "Gate it.", source="triage")]
        lines = self.generated(self.render(concept_page(["ruling: r-relay", "ruling: r-triage"]), entries))
        relay = self.line_with(lines, "Relay it.")
        triage = self.line_with(lines, "Gate it.")
        self.assertLess(lines.index(relay), lines.index(triage), "the older quoted ruling should lead the newer unquoted one: %r" % lines)

    def test_concept_no_quote_source_prints_whole_with_no_cut_marker_and_no_owner_label(self):
        source = "Owner, 14:12 CST, relayed by the consultant for the merge pilot"
        self.assertGreater(len(source), 40, "scope: the fixture source must be longer than the old 40-character cut")
        entry = concept_entry("r-long", AT, "Keep docs short.", source=source)
        lines = self.generated(self.render(concept_page(["ruling: r-long"]), [entry]))
        self.assertEqual(lines, [concept_store_line(source, AT, "Keep docs short.", "store r-long")],
                         "a source with no quote should print whole, with no cut marker and no owner label: %r" % lines)

    def test_concept_no_quote_multi_line_source_keeps_its_first_line_and_counts_the_rest(self):
        source = "Sim Manager pick a\nSecond source line, must not show.\nThird source line."
        entry = concept_entry("r-multi", AT, "Keep docs short.", source=source)
        lines = self.generated(self.render(concept_page(["ruling: r-multi"]), [entry]))
        self.assertEqual(lines, [concept_store_line("Sim Manager pick a", AT, "Keep docs short.", "store r-multi", more=2)],
                         "a multi-line source should print its first line plus ' (+2 lines)' for the two after it: %r" % lines)

    def test_concept_quote_gives_the_owner_label_whatever_the_source(self):
        entry = concept_entry("r-consult", AT, "Gate it.", source="Consultant's pick", quote="Gate the merge.")
        lines = self.generated(self.render(concept_page(["ruling: r-consult"]), [entry]))
        self.assertEqual(lines, [concept_line("owner", AT, "Gate the merge.", "store r-consult")],
                         "a ruling with a quote should carry the owner label whatever its source: %r" % lines)

    def test_concept_no_quote_owner_source_is_not_in_the_owner_group(self):
        entries = [concept_entry("r-quoted", "2026-11-10T09:00:00-06:00", "Keep it small.", source="Consultant's pick", quote="Keep it small."),
                   concept_entry("r-new", "2026-11-22T09:00:00-06:00", "Gate it.", source="Owner, 14:12 CST")]
        lines = self.generated(self.render(concept_page(["ruling: r-quoted", "ruling: r-new"]), entries))
        quoted = self.line_with(lines, "Keep it small.")
        plain = self.line_with(lines, "Gate it.")
        self.assertLess(lines.index(quoted), lines.index(plain), "the owner group holds only quoted rulings, so the newer unquoted one must sort after: %r" % lines)
        self.assertEqual(plain, concept_store_line("Owner, 14:12 CST", "2026-11-22T09:00:00-06:00", "Gate it.", "store r-new"),
                         "an unquoted owner-looking source should print as written with no owner label: %r" % plain)

    def test_concept_consultant_source_with_no_quote_is_not_owner(self):
        entries = [concept_entry("r-quoted", "2026-11-10T09:00:00-06:00", "Keep it small.", source="owner", quote="Keep it small."),
                   concept_entry("r-pick", "2026-11-22T09:00:00-06:00", "Gate it.", source="Consultant's pick, not owner-typed")]
        lines = self.generated(self.render(concept_page(["ruling: r-quoted", "ruling: r-pick"]), entries))
        quoted = self.line_with(lines, "Keep it small.")
        pick = self.line_with(lines, "Gate it.")
        self.assertLess(lines.index(quoted), lines.index(pick), "a consultant source with no quote is not owner, so it must sort after the quoted owner ruling: %r" % lines)
        self.assertEqual(pick, concept_store_line("Consultant's pick, not owner-typed", "2026-11-22T09:00:00-06:00", "Gate it.", "store r-pick"),
                         "a consultant source with no quote should print as written with no owner label: %r" % pick)

    def test_concept_newest_first_by_instant_within_a_group(self):
        # A is 05:00 UTC on 11-21 and B is 02:00 UTC on 11-21, so A is the newer. Sorting the text of `at` gets this wrong.
        entries = [concept_entry("r-a", "2026-11-20T23:00:00-06:00", "Newest ruling A.", quote="Newest ruling A."),
                   concept_entry("r-b", "2026-11-21T02:00:00+00:00", "Second ruling B.", quote="Second ruling B."),
                   concept_entry("r-c", "2026-11-10T09:00:00-06:00", "Oldest ruling C.", quote="Oldest ruling C.")]
        lines = self.generated(self.render(concept_page(["ruling: r-a", "ruling: r-b", "ruling: r-c"]), entries))
        positions = [lines.index(self.line_with(lines, text)) for text in ("Newest ruling A.", "Second ruling B.", "Oldest ruling C.")]
        self.assertEqual(positions, sorted(positions), "want newest first by instant, got lines %r" % lines)

    def test_concept_record_lines_come_after_the_store_lines(self):
        files = {"docs/decisions/concept-decision.md": concept_decision([MERGE_BULLET, GREEN_BULLET])}
        page = concept_page(["record: concept-decision", "ruling: r-one"])
        lines = self.generated(self.render(page, [concept_entry("r-one", AT, "One.", quote="Ruling one.")], files=files))
        record = self.record_lines(lines, "concept-decision")
        self.assertEqual(len(record), 2, "want one record line per bold ruling bullet, got %r" % record)
        store = lines.index(self.line_with(lines, "Ruling one."))
        self.assertGreater(min(lines.index(line) for line in record), store, "a record line comes before the store line: %r" % lines)

    def test_concept_only_members_render(self):
        entries = [concept_entry("r-in", AT, "In.", quote="Member ruling."), concept_entry("r-out", AT, "Out.", quote="Stranger ruling.")]
        lines = self.generated(self.render(concept_page(["ruling: r-in"]), entries))
        self.assertEqual(lines, [concept_line("owner", AT, "Member ruling.", "store r-in")])

    # A newer ruling that supersedes a member ends the member's line with a neutral pointer, " — newer ruling: <id>".
    # Only an open, checked ruling newer than the member gives one. "Closed" can mean landed on main or a duplicate, so
    # a closed member gets no mark, and a closed ruling gives no pointer.
    def test_concept_open_checked_newer_superseder_adds_a_newer_ruling_pointer(self):
        old = concept_entry("r-old", AT, "Old ruling.", quote="Old ruling.", status="open")
        new = concept_entry("r-new", NEWER_AT, "New ruling.", quote="New ruling.", status="open",
                            supersedes=[{"kind": "ruling", "ref": "r-old"}])
        self.assertGreater(hook_catalog.ruled_store.entry_instant(new), hook_catalog.ruled_store.entry_instant(old),
                           "scope: the superseding entry must be the newer one")
        self.assertFalse(hook_catalog.ruled_store.is_unchecked(new), "scope: the superseding entry must be checked")
        lines = self.generated(self.render(concept_page(["ruling: r-old"]), [old, new]))
        self.assertEqual(lines, [concept_line("owner", AT, "Old ruling.", "store r-old", newer="r-new")],
                         "an open, checked, newer superseder should end the member's line with its pointer: %r" % lines)

    def test_concept_closed_superseder_adds_no_pointer(self):
        old = concept_entry("r-old", AT, "Old ruling.", quote="Old ruling.", status="open")
        new = concept_entry("r-new", NEWER_AT, "New ruling.", quote="New ruling.", status="closed",
                            supersedes=[{"kind": "ruling", "ref": "r-old"}])
        self.assertEqual(new["status"], "closed", "scope: the superseding entry must be closed")
        lines = self.generated(self.render(concept_page(["ruling: r-old"]), [old, new]))
        self.assertEqual(lines, [concept_line("owner", AT, "Old ruling.", "store r-old")],
                         "a closed superseder should add no pointer to the member's line: %r" % lines)

    def test_concept_unchecked_superseder_adds_no_pointer(self):
        old = concept_entry("r-old", AT, "Old ruling.", quote="Old ruling.", status="open")
        new = concept_entry("r-new", NEWER_AT, "New ruling.", quote="New ruling.", status="open",
                            supersedes=[{"kind": "ruling", "ref": "r-old"}], supersedes_none=UNREAD)
        self.assertTrue(hook_catalog.ruled_store.is_unchecked(new), "scope: the superseding entry must be unchecked")
        lines = self.generated(self.render(concept_page(["ruling: r-old"]), [old, new]))
        self.assertEqual(lines, [concept_line("owner", AT, "Old ruling.", "store r-old")],
                         "an unchecked superseder should add no pointer to the member's line: %r" % lines)

    def test_concept_older_superseder_adds_no_pointer(self):
        old = concept_entry("r-old", AT, "Old ruling.", quote="Old ruling.", status="open")
        older = concept_entry("r-older", OLDER_AT, "Older ruling.", quote="Older ruling.", status="open",
                              supersedes=[{"kind": "ruling", "ref": "r-old"}])
        self.assertLess(hook_catalog.ruled_store.entry_instant(older), hook_catalog.ruled_store.entry_instant(old),
                        "scope: the superseding entry must be the older one")
        lines = self.generated(self.render(concept_page(["ruling: r-old"]), [old, older]))
        self.assertEqual(lines, [concept_line("owner", AT, "Old ruling.", "store r-old")],
                         "an older superseder should add no pointer to the member's line: %r" % lines)

    def test_concept_closed_member_gets_no_mark(self):
        shut = concept_entry("r-shut", AT, "Shut ruling.", status="closed")
        lines = self.generated(self.render(concept_page(["ruling: r-shut"]), [shut]))
        self.assertEqual(lines, [concept_store_line("owner", AT, "Shut ruling.", "store r-shut")],
                         "a closed member should print as it does today, with no mark: %r" % lines)

    def test_concept_open_member_nothing_supersedes_prints_with_no_mark(self):
        open_entry = concept_entry("r-open", AT, "Open ruling.", quote="Open ruling.", status="open")
        newer = concept_entry("r-other", NEWER_AT, "Other ruling.", quote="Other ruling.", status="open",
                              supersedes=[{"kind": "ruling", "ref": "r-elsewhere"}])
        self.assertNotIn("r-open", [item["ref"] for item in newer["supersedes"]], "scope: the newer entry must not supersede the member")
        self.assertTrue(hook_catalog.ruled_store.entry_instant(newer) > hook_catalog.ruled_store.entry_instant(open_entry)
                        and not hook_catalog.ruled_store.is_unchecked(newer),
                        "scope: the other entry must be open, checked and newer, so only the id it names keeps the pointer away")
        lines = self.generated(self.render(concept_page(["ruling: r-open"]), [open_entry, newer]))
        self.assertEqual(lines, [concept_line("owner", AT, "Open ruling.", "store r-open")],
                         "an open member nothing supersedes should print as it does today: %r" % lines)

    def test_concept_superseder_naming_a_longer_id_gives_no_pointer(self):
        # "r-older" begins with the member's id, so a prefix match would point the member at a ruling about another id.
        old = concept_entry("r-old", AT, "Old ruling.", quote="Old ruling.", status="open")
        longer = concept_entry("r-new", NEWER_AT, "New ruling.", quote="New ruling.", status="open",
                               supersedes=[{"kind": "ruling", "ref": "r-older"}])
        self.assertTrue(hook_catalog.ruled_store.entry_instant(longer) > hook_catalog.ruled_store.entry_instant(old),
                        "scope: the superseding entry must be newer, so only the id decides")
        lines = self.generated(self.render(concept_page(["ruling: r-old"]), [old, longer]))
        self.assertEqual(lines, [concept_line("owner", AT, "Old ruling.", "store r-old")],
                         "a superseder that names a longer id should add no pointer to the member: %r" % lines)

    def test_concept_superseder_at_the_members_own_instant_gives_no_pointer(self):
        old = concept_entry("r-old", AT, "Old ruling.", quote="Old ruling.", status="open")
        same = concept_entry("r-new", AT, "New ruling.", quote="New ruling.", status="open",
                             supersedes=[{"kind": "ruling", "ref": "r-old"}])
        self.assertEqual(hook_catalog.ruled_store.entry_instant(same), hook_catalog.ruled_store.entry_instant(old),
                         "scope: the superseding entry must share the member's instant")
        lines = self.generated(self.render(concept_page(["ruling: r-old"]), [old, same]))
        self.assertEqual(lines, [concept_line("owner", AT, "Old ruling.", "store r-old")],
                         "a superseder at the member's own instant is not newer, so it adds no pointer: %r" % lines)

    def test_concept_guard_rule_ref_to_the_id_gives_no_pointer(self):
        old = concept_entry("r-old", AT, "Old ruling.", quote="Old ruling.", status="open")
        guard = concept_entry("r-new", NEWER_AT, "New ruling.", quote="New ruling.", status="open",
                              supersedes=[{"kind": "guard-rule", "ref": "r-old"}])
        self.assertEqual(hook_catalog.ruled_store.guard_rule_id("r-old"), "r-old",
                         "scope: the ref must read as the member's id, so only its kind decides")
        lines = self.generated(self.render(concept_page(["ruling: r-old"]), [old, guard]))
        self.assertEqual(lines, [concept_line("owner", AT, "Old ruling.", "store r-old")],
                         "a guard-rule ref names no ruling, so it adds no pointer: %r" % lines)

    def test_concept_newest_of_two_open_superseders_is_the_one_pointed_at(self):
        old = concept_entry("r-old", AT, "Old ruling.", quote="Old ruling.", status="open")
        first = concept_entry("r-new", NEWER_AT, "First newer.", quote="First newer.", status="open",
                              supersedes=[{"kind": "ruling", "ref": "r-old"}])
        second = concept_entry("r-newest", "2026-11-22T09:00:00-06:00", "Second newer.", quote="Second newer.", status="open",
                               supersedes=[{"kind": "ruling", "ref": "r-old"}])
        self.assertLess(hook_catalog.ruled_store.entry_instant(first), hook_catalog.ruled_store.entry_instant(second),
                        "scope: the second superseder must be the newest")
        lines = self.generated(self.render(concept_page(["ruling: r-old"]), [old, first, second]))
        self.assertEqual(lines, [concept_line("owner", AT, "Old ruling.", "store r-old", newer="r-newest")],
                         "with two open, checked, newer superseders the pointer should name the newest: %r" % lines)

    def test_concept_store_text_line_ends_with_the_pointer_too(self):
        old = concept_entry("r-old", AT, "Old ruling.", status="open")  # no quote, so the store-text form
        new = concept_entry("r-new", NEWER_AT, "New ruling.", quote="New ruling.", status="open",
                            supersedes=[{"kind": "ruling", "ref": "r-old"}])
        self.assertNotIn("quote", old, "scope: the member must be the store-text form")
        lines = self.generated(self.render(concept_page(["ruling: r-old"]), [old, new]))
        self.assertEqual(lines, [concept_store_line("owner", AT, "Old ruling.", "store r-old", newer="r-new")],
                         "a store-text line should end with the pointer as a quoted line does: %r" % lines)

    def test_concept_superseder_absent_at_the_recorded_commit_changes_nothing_until_the_tip_has_it(self):
        root = self.store_repo({self.FIXTURE_PAGE: concept_page(["ruling: r-old"])},
                               [concept_entry("r-old", AT, "Old ruling.", quote="Old ruling.")])
        path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
        recorded = self.head(root)
        self.assertEqual(self.cli(root)[0], 0, "--concepts should write the page")
        before = read(path)
        self.assertIn("\n" + self.built_from(recorded) + "\n", before, "the written page does not record its store commit")
        tip = self.add_store_commit(root, [concept_entry("r-new", NEWER_AT, "New ruling.", quote="New ruling.", status="open",
                                                         supersedes=[{"kind": "ruling", "ref": "r-old"}])])
        self.assertIn("r-new", [e.get("id") for e in hook_catalog.ruled_store.read_store(root, tip)[0]],
                      "scope: the superseding entry must be in the tip store")
        self.assertNotIn("r-new", [e.get("id") for e in hook_catalog.ruled_store.read_store(root, recorded)[0]],
                         "scope: the superseding entry must be absent at the recorded commit")
        code, out = self.cli_text(root, "--check")
        self.assertEqual(code, 0, "a superseder absent at the page's recorded commit should change nothing, so --check should exit 0, got %d (output %r)" % (code, out))
        self.assertEqual(read(path), before, "--check should leave the page's bytes alone")
        self.assertEqual(self.cli(root)[0], 0, "--concepts should rewrite the page from the tip")
        marked = self.generated(read(path))
        self.assertEqual(marked, [concept_line("owner", AT, "Old ruling.", "store r-old", newer="r-new")],
                         "rewritten from the tip, where the open, checked, newer superseder is stored, the member should end with its pointer: %r" % marked)

    def test_concept_unknown_ruling_id_prints_an_unknown_line(self):
        lines = self.generated(self.render(concept_page(["ruling: r-missing"])))
        unknown = [line for line in lines if line.startswith("- unknown:")]
        self.assertTrue(any("r-missing" in line for line in unknown), "no '- unknown:' line names r-missing: %r" % lines)

    def test_concept_missing_record_prints_an_unknown_line(self):
        lines = self.generated(self.render(concept_page(["record: no-such-decision"])))
        unknown = [line for line in lines if line.startswith("- unknown:")]
        self.assertTrue(any("no-such-decision" in line for line in unknown), "no '- unknown:' line names no-such-decision: %r" % lines)

    def test_concept_record_member_gives_one_line_per_bold_ruling_bullet(self):
        files = {"docs/decisions/concept-decision.md": concept_decision([MERGE_BULLET, GREEN_BULLET])}
        lines = self.generated(self.render(concept_page(["record: concept-decision"]), files=files))
        record = self.record_lines(lines, "concept-decision")
        self.assertEqual(len(record), 2, "want one record line per bold ruling bullet, got %r" % record)
        self.line_with(record, MERGE_HEAD)
        self.line_with(record, GREEN_HEAD)
        self.assertFalse([line for line in lines if PLAIN_SENTENCE in line], "a plain sentence in the ruling section got a line: %r" % lines)

    def test_concept_control_record_fixture_has_its_bullets_under_the_ruling_heading(self):
        text = concept_decision([MERGE_BULLET, GREEN_BULLET])
        ruling = text[text.index("## The ruling"):text.index("## Next")]
        self.assertIn(MERGE_BULLET, ruling, "scope: the first bullet is not under ## The ruling")
        self.assertIn(GREEN_BULLET, ruling, "scope: the second bullet is not under ## The ruling")

    def test_concept_bold_bullet_gives_a_head_line_with_the_bold_head_only(self):
        files = {"docs/decisions/concept-decision.md": concept_decision([MERGE_BULLET])}
        lines = self.generated(self.render(concept_page(["record: concept-decision"]), files=files))
        head = self.line_with(lines, MERGE_HEAD)
        self.assertIn("concept-decision", head, "the head line does not name its record: %r" % head)
        self.assertIn("2026-11-20", head, "the head line does not carry the bullet's date: %r" % head)
        self.assertNotIn(MERGE_BODY, head, "the head line shows the bullet body, not the bold head only: %r" % head)

    def test_concept_head_line_takes_the_bullets_first_date(self):
        bullet = "- **Keep the pilot small** Owner ruling, 2026-11-21: reviewed on 2026-11-20, then again on 2026-11-22."
        files = {"docs/decisions/concept-decision.md": concept_decision([bullet])}
        lines = self.generated(self.render(concept_page(["record: concept-decision"]), files=files))
        head = self.line_with(lines, "Keep the pilot small")
        self.assertIn("2026-11-21", head, "the head line does not carry the bullet's first date: %r" % head)
        for other in ("2026-11-20", "2026-11-22"):
            self.assertNotIn(other, head, "the head line carries a date that is not the first one (%s): %r" % (other, head))

    def test_concept_bullet_with_no_date_says_no_date(self):
        bullet = "- **Keep the pilot small** Owner ruling: one page."
        files = {"docs/decisions/concept-decision.md": concept_decision([bullet])}
        lines = self.generated(self.render(concept_page(["record: concept-decision"]), files=files))
        head = self.line_with(lines, "Keep the pilot small")
        self.assertIn("no date", head, "a bullet with no date should give 'no date': %r" % head)

    def test_concept_bullet_outside_the_ruling_section_gets_no_line(self):
        stray = "- **Stray head** Owner ruling, 2026-11-22: stray text."
        text = "# Merge pilot decision\n\n## Context\n\n" + stray + "\n\n## The ruling\n\n" + MERGE_BULLET + "\n"
        files = {"docs/decisions/concept-decision.md": text}
        lines = self.generated(self.render(concept_page(["record: concept-decision"]), files=files))
        self.line_with(lines, MERGE_HEAD)
        self.assertFalse([line for line in lines if "Stray head" in line or "stray text" in line],
                         "a bullet outside ## The ruling got a line: %r" % lines)

    def test_concept_record_without_a_ruling_section_gives_an_unknown_line(self):
        lines = self.record_render("# Merge pilot decision\n\n## Context\n\nOwner ruling, 2026-11-20: keep the pilot to one page.\n")
        self.assertEqual(lines, ["- unknown: record concept-decision has no ruling section"],
                         "a record with neither ## The ruling nor ## Ruling should give one unknown line, got %r" % lines)

    def test_concept_ruling_heading_alone_is_a_ruling_section(self):
        record = self.record_lines(self.record_render(concept_decision([MERGE_BULLET, GREEN_BULLET], heading="## Ruling")), "concept-decision")
        self.assertEqual(len(record), 2, "a ## Ruling section should give one record line per bold bullet, got %r" % record)
        self.line_with(record, MERGE_HEAD)
        self.line_with(record, GREEN_HEAD)

    def test_concept_ruling_section_with_no_bold_bullet_gives_one_summary_line(self):
        for heading in ("## The ruling", "## Ruling"):
            with self.subTest(heading=heading):
                lines = self.record_render(concept_decision(heading=heading, sentence=SUMMARY_FIRST))
                self.assertEqual(len(lines), 1, "want one line for the record, got %r" % lines)
                line = lines[0]
                self.assertFalse(line.startswith("- unknown:"), "a record with a ruling section gave an unknown line: %r" % line)
                self.assertIn("Merge pilot decision", line, "the summary line does not name the record's title: %r" % line)
                self.assertIn("concept-decision", line, "the summary line does not name the record slug: %r" % line)
                self.assertIn("2026-11-20", line, "the summary line does not carry the ruling section's first date: %r" % line)
                self.assertIn("don't gate the pilot on a # label", line, "the summary line lacks the first sentence: %r" % line)

    def test_concept_summary_line_has_the_first_sentence_only(self):
        record = self.record_lines(self.record_render(concept_decision(sentence=SUMMARY_FIRST + " " + SUMMARY_LATER)), "concept-decision")
        self.assertEqual(len(record), 1, "want one summary line for the record, got %r" % record)
        self.assertIn("don't gate the pilot on a # label", record[0], "the summary line lacks the first sentence: %r" % record[0])
        self.assertNotIn(SUMMARY_LATER, record[0], "the summary line carries a sentence after the first: %r" % record[0])

    def test_concept_summary_line_cuts_the_first_sentence_at_160_characters(self):
        self.assertGreater(len(LONG_SENTENCE), 161, "scope: the fixture sentence is too short to reach the 160 cut")
        record = self.record_lines(self.record_render(concept_decision(sentence=LONG_SENTENCE)), "concept-decision")
        self.assertEqual(len(record), 1, "want one summary line for the record, got %r" % record)
        self.assertIn(LONG_SENTENCE[:160], record[0], "the summary line does not hold the first 160 characters: %r" % record[0])
        self.assertNotIn(LONG_SENTENCE[:161], record[0], "the summary line holds more than 160 characters of the sentence: %r" % record[0])

    def test_concept_empty_ruling_section_gives_no_empty_code_span(self):
        record = self.record_lines(self.record_render(concept_decision(heading="## Ruling", sentence="")), "concept-decision")
        self.assertEqual(len(record), 1, "want one summary line for the record, got %r" % record)
        self.assertNotIn("``", record[0], "the summary line of an empty ruling section holds an empty code span: %r" % record[0])

    def test_concept_empty_ruling_section_says_no_text_in_place_of_the_span(self):
        record = self.record_lines(self.record_render(concept_decision(heading="## Ruling", sentence="")), "concept-decision")
        self.assertEqual(len(record), 1, "want one summary line for the record, got %r" % record)
        self.assertIn("ruling text: no text", record[0], "the summary line does not say 'no text' in place of the span: %r" % record[0])

    def test_concept_first_sentence_holding_e_g_is_not_cut_at_e_g(self):
        sentence = "Owner ruling, 2026-11-20: keep the docs short, e.g. the README and the map, and nothing else."
        record = self.record_lines(self.record_render(concept_decision(sentence=sentence)), "concept-decision")
        self.assertEqual(len(record), 1, "want one summary line for the record, got %r" % record)
        self.assertIn(sentence, record[0], "the first sentence was cut at 'e.g.': %r" % record[0])

    def test_concept_four_backtick_fence_holding_a_three_backtick_line_does_not_end_the_section(self):
        sentence = "Owner ruling, 2026-11-20: keep the pilot small."
        text = ("# Merge pilot decision\n\n## Context\n\nBackground only.\n\n## The ruling\n\n"
                "````\n```\n## Not a heading\n````\n\n" + sentence + "\n\n## Next\n\nPlain notes.\n")
        record = self.record_lines(self.record_render(text), "concept-decision")
        self.assertEqual(len(record), 1, "want one summary line for the record, got %r" % record)
        self.assertIn(sentence, record[0], "a four-backtick fence ended the ruling section, so the sentence after it is not shown: %r" % record[0])

    def test_concept_summary_that_would_end_inside_a_quote_runs_to_the_quote_close(self):
        sentence = 'Owner ruling, 2026-11-20: she wrote "Ship it. Now." and left.'
        record = self.record_lines(self.record_render(concept_decision(sentence=sentence)), "concept-decision")
        self.assertEqual(len(record), 1, "want one summary line for the record, got %r" % record)
        self.assertIn('"Ship it. Now."', record[0], "the summary ends inside an open double quote, so the quote's close is missing: %r" % record[0])
        self.assertNotIn("and left", record[0], "the summary runs past the quote's close: %r" % record[0])

    def test_concept_summary_past_160_inside_an_open_quote_ends_with_the_cut_and_no_open_quote(self):
        sentence = 'Owner ruling, 2026-11-20: "' + "pilot " * 40 + 'end."'
        self.assertGreater(len(sentence), 161, "scope: the fixture sentence is too short to reach the 160 cut")
        record = self.record_lines(self.record_render(concept_decision(sentence=sentence)), "concept-decision")
        self.assertEqual(len(record), 1, "want one summary line for the record, got %r" % record)
        summary = next((content for _whole, content in code_spans(record[0]) if "Owner ruling" in content), "")
        self.assertTrue(summary.endswith("…"), "the summary cut past 160 characters has no cut marker: %r" % summary)
        self.assertEqual(summary.count('"') % 2, 0, "the cut summary ends inside an open double quote: %r" % summary)

    def test_concept_summary_line_says_no_date_when_the_ruling_section_has_none(self):
        record = self.record_lines(self.record_render(concept_decision(heading="## Ruling", sentence="Keep the pilot to one page.")),
                                   "concept-decision")
        self.assertEqual(len(record), 1, "want one summary line for the record, got %r" % record)
        self.assertIn("no date", record[0], "a ruling section with no date should give 'no date': %r" % record[0])

    def test_concept_regenerates_only_the_block_and_keeps_every_byte_outside_it(self):
        purpose = ("Purpose: it's a pilot, the café way.\n"
                   "Use `<!--` to open a comment, and keep a ` mark alone.\n\n"
                   "```\n- ruling: ghost-id\n```\n")
        page = concept_page(["ruling: r-one", "ruling: r-two"], purpose=purpose, block="STALE JUNK\n",
                            tail="Notes: ünïcode, last line.\n")
        entries = [concept_entry("r-one", AT, "One.", quote="Ruling one."),
                   concept_entry("r-two", "2026-11-21T09:00:00-06:00", "Two.", quote="Ruling two.")]
        out = self.render(page, entries)
        self.assertCountEqual(self.generated(out), [concept_line("owner", AT, "Ruling one.", "store r-one"),
                                                    concept_line("owner", "2026-11-21T09:00:00-06:00", "Ruling two.", "store r-two")])
        self.assertTrue(out.startswith(page[:page.index(CONCEPT_BEGIN)]), "bytes before the block changed")
        self.assertTrue(out.endswith(page[page.index(CONCEPT_END) + len(CONCEPT_END):]), "bytes after the block changed")
        self.assertNotIn("STALE JUNK", out, "the old block text survived")

    def test_concept_second_render_of_its_own_output_is_the_same_text(self):
        entries = [concept_entry("r-one", AT, "One.", quote="Ruling one.")]
        first = self.render(concept_page(["ruling: r-one"]), entries)
        self.assertEqual(self.generated(first), [concept_line("owner", AT, "Ruling one.", "store r-one")])
        self.assertEqual(self.render(first, entries), first, "a second render changed the text")

    def test_concept_no_members_leave_an_empty_block(self):
        out = self.render(concept_page([]))
        self.assertEqual([line for line in self.block(out) if line.strip()], [], "an empty Members list left block lines")
        self.assertNotIn("STALE JUNK", out, "the old block text survived")

    def test_concept_forty_rulings_get_forty_lines(self):
        entries = [concept_entry("r-%02d" % n, "2026-11-01T09:%02d:00-06:00" % n, "Ruling %d." % n, quote="Ruling %d." % n)
                   for n in range(40)]
        lines = self.generated(self.render(concept_page(["ruling: r-%02d" % n for n in range(40)]), entries))
        self.assertEqual(len(lines), 40, "want one line per ruling, got %d: %r" % (len(lines), lines))
        for n in range(40):
            self.line_with(lines, "Ruling %d." % n)

    def test_quote_is_wrapped_in_a_code_span(self):
        quote = "Ship the pilot merge."
        entry = concept_entry("r-span", AT, "Ship it.", quote=quote)
        line = self.line_with(self.generated(self.render(concept_page(["ruling: r-span"]), [entry])), quote)
        spans = code_spans(line)
        self.assertIn(('`"%s"`' % quote, '"%s"' % quote), spans,
                      "the quote is not one code span of the form `\"quote\"`: spans %r in %r" % (spans, line))
        outside = line
        for whole, _content in spans:
            outside = outside.replace(whole, "")
        self.assertNotIn(quote, outside, "the quote also stands outside its code span: %r" % line)

    def test_quote_with_backticks_takes_a_fence_one_longer_than_its_longest_run(self):
        quote = "Use `x` and ``y`` here."  # the longest run is two backticks, so the fence is three, padded with a space
        entry = concept_entry("r-fence", AT, "Use it.", quote=quote)
        line = self.line_with(self.generated(self.render(concept_page(["ruling: r-fence"]), [entry])), quote)
        spans = code_spans(line)
        self.assertIn(('``` "%s" ```' % quote, '"%s"' % quote), spans,
                      "the quote is not one code span with a three-backtick fence and a space pad: spans %r in %r" % (spans, line))

    def test_code_span_reader_closes_on_a_run_of_its_own_length_and_takes_one_pad_space(self):
        """The control for the two cases above: the reader closes a span only on a run of its own length, and takes one
        space off each end, so a red case there is the generator's doing, not the reader's."""
        line = 'x `` "a `b` c" `` and `d`'
        self.assertEqual(code_spans(line), [('`` "a `b` c" ``', '"a `b` c"'), ("`d`", "d")])

    # The CLI cases run `hook_catalog.py --concepts` as a subprocess. Its store is a fixture repo whose own
    # origin/roadmap ref holds the rulings, so no case reads the real origin/roadmap.
    FIXTURE_PAGE = "docs/concepts/x.md"

    def git(self, root, *args):
        """One git start in the fixture repo `root`, as fixture_git runs it."""
        fixture_git(root, *args)

    def store_repo(self, files, rulings):
        """A fixture repo with `files` in its working tree, and origin/roadmap a ref of its own that holds each ruling
        as roadmap/rulings/<id>.json. The CLI reads that ref through lint/ruled_store.py."""
        root = self.tree(files)
        for entry in rulings:
            put(root, "roadmap/rulings/%s.json" % entry["id"], json.dumps(entry))
        self.git(root, "init", "-q")
        self.git(root, "add", "-A")
        self.git(root, "commit", "-q", "--no-verify", "-m", "store")
        self.git(root, "update-ref", "refs/remotes/origin/roadmap", "HEAD")
        return root

    def cli(self, root, *args):
        """(exit code, stdout) of `hook_catalog.py --concepts` with `args`, run as a subprocess on the fixture repo `root`."""
        code, out, _err = generator(root, "--concepts", *args)
        return code, out

    def cli_text(self, root, *args):
        """(exit code, stdout and stderr together): for a case that does not say which stream carries the message."""
        code, out, err = generator(root, "--concepts", *args)
        return code, out + err

    def git_out(self, root, *args):
        """The stdout of one git start in the fixture repo `root`, run the way self.git runs it."""
        env = {key: value for key, value in os.environ.items() if key not in hook_catalog.ruled_store.STRIPPED}
        done = subprocess.run(["git", "-C", root, *args], check=True, env=env, capture_output=True, text=True, timeout=60)
        return done.stdout.strip()

    def head(self, root):
        return self.git_out(root, "rev-parse", "HEAD")

    def built_from(self, sha):
        """The one generated line that records the store commit a page was built from."""
        return "Built from store commit %s" % sha

    def decisions_store(self, pages, decisions):
        """A rolled-out fixture repo: `pages` (path -> text) and `decisions` (slug -> text, under docs/decisions), with one
        ruling in the store. --concepts writes the pages first, so each one is fresh when a case runs the check."""
        files = {".claude/layout-extras.json": ROLLED_OUT_EXTRAS}
        files.update(pages)
        files.update(("docs/decisions/%s.md" % slug, text) for slug, text in decisions.items())
        root = self.store_repo(files, [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
        code, out = self.cli(root)
        self.assertEqual(code, 0, "scope: --concepts should write the pages of the fixture, got %d (stdout %r)" % (code, out))
        return root

    def add_store_commit(self, root, rulings, files=None, move_store=True):
        """One more commit on the fixture's HEAD, holding `rulings` and `files` (path -> text). origin/roadmap moves to it
        unless move_store is False. Returns the new HEAD's sha."""
        for entry in rulings:
            put(root, "roadmap/rulings/%s.json" % entry["id"], json.dumps(entry))
        for rel, text in (files or {}).items():
            put(root, rel, text)
        self.git(root, "add", "-A")
        self.git(root, "commit", "-q", "--no-verify", "-m", "store")
        if move_store:
            self.git(root, "update-ref", "refs/remotes/origin/roadmap", "HEAD")
        return self.head(root)

    def test_concept_check_exits_1_and_names_a_stale_page(self):
        root = self.store_repo({self.FIXTURE_PAGE: concept_page(["ruling: r-one"])}, [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
        path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
        state = hook_catalog.ruled_store.read_store(root)[1]
        self.assertEqual(state, "ok", "the fixture store must read ok, or the exit code says nothing about staleness (got %r)" % state)
        before = read(path)
        code, out = self.cli(root, "--check")
        self.assertEqual(code, 1, "--concepts --check on a stale page should exit 1, got %d (stdout %r)" % (code, out))
        self.assertIn(self.FIXTURE_PAGE, out, "--concepts --check should name the stale page, got %r" % out)
        self.assertEqual(read(path), before, "--concepts --check should leave the page's bytes alone")

    def test_concept_check_exits_0_on_a_fresh_page(self):
        # Three rows: the page alone; a rolled-out repo whose one decision sits on the page, beside a README; and one
        # decision on two pages. Every decision is on a page, so the check passes (decision shared-savings-every-surface, Read C).
        rows = {
            "page alone": {self.FIXTURE_PAGE: concept_page(["ruling: r-one"])},
            "decision on the page": {
                self.FIXTURE_PAGE: concept_page(["ruling: r-one", "record: placed-decision"]),
                ".claude/layout-extras.json": ROLLED_OUT_EXTRAS,
                "docs/decisions/placed-decision.md": concept_decision([MERGE_BULLET]),
                "docs/decisions/README.md": "# Decisions\n\nOne file per decision.\n",
            },
            "decision on two pages": {
                self.FIXTURE_PAGE: concept_page(["record: shared-decision"]),
                "docs/concepts/second-page.md": concept_page(["record: shared-decision"]),
                ".claude/layout-extras.json": ROLLED_OUT_EXTRAS,
                "docs/decisions/shared-decision.md": concept_decision([MERGE_BULLET]),
            },
        }
        for name, files in rows.items():
            with self.subTest(name):
                root = self.store_repo(files, [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
                path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
                self.assertEqual(self.cli(root)[0], 0, "--concepts should write the page")
                self.assertIn("\n" + self.built_from(self.head(root)) + "\n", read(path), "the written page does not record its store commit")
                code, out = self.cli(root, "--check")
                self.assertEqual(code, 0, "--concepts --check on a fresh page with every decision on it should exit 0, got %d (stdout %r)" % (code, out))
                code, out, err = generator(root, "--decisions-listed")
                self.assertEqual(code, 0, "--decisions-listed on a fresh page with every decision on it should exit 0, got %d (output %r)" % (code, out + err))

    # The plain check, with no --concepts, is the one CI runs, so it must catch a stale concept page too.
    def test_plain_check_exits_1_and_names_a_stale_concept_page(self):
        root = self.store_repo({self.FIXTURE_PAGE: concept_page(["ruling: r-one"])}, [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
        path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
        state = hook_catalog.ruled_store.read_store(root)[1]
        self.assertEqual(state, "ok", "the fixture store must read ok, or the exit code says nothing about staleness (got %r)" % state)
        sha = self.head(root)
        self.assertEqual(self.cli(root)[0], 0, "--concepts should write the page")
        page = read(path)
        self.assertIn("\n" + self.built_from(sha) + "\n", page, "the written page does not record the store commit it was built from")
        edited = page.replace('"Ruling one."', '"Ruling one, edited by hand."')
        self.assertNotEqual(edited, page, "scope: the hand edit changed nothing")
        put(root, self.FIXTURE_PAGE, edited)
        code, out, err = generator(root, "--check")
        self.assertEqual(code, 1, "plain --check on a page whose block is stale should exit 1, got %d (output %r)" % (code, out + err))
        self.assertIn(self.FIXTURE_PAGE, out + err, "plain --check should name the stale concept page, got %r" % (out + err))
        self.assertEqual(read(path), edited, "plain --check should leave the page's bytes alone")
        code, out, err = generator(root, "--decisions-listed")
        self.assertEqual(code, 0, "--decisions-listed reads no page block, so a stale concept page exits 0, got %d (output %r)" % (code, out + err))

    def test_plain_check_exits_0_on_a_fresh_concept_page(self):
        root = self.store_repo({self.FIXTURE_PAGE: concept_page(["ruling: r-one"])},
                               [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
        self.assertEqual(self.cli(root)[0], 0, "--concepts should write the page")
        code, out, err = generator(root, "--check")
        self.assertEqual(code, 0, "plain --check on a fresh concept page should exit 0, got %d (output %r)" % (code, out + err))

    # Read C (decision shared-savings-every-surface): a decision under docs/decisions that no concept page lists fails the check.
    # A decision that two pages list is on a page, so the check does not name it beside the orphan. Each row lists the orphan
    # in one form that is no `- record:` member of a concept page, so the orphan is still named: a slug in prose, a
    # case-different slug, a fenced member, a README, a `- ruling:` member (listed_record_slugs, decisions_on_no_page).
    def test_concept_check_exits_1_and_names_a_decision_on_no_page(self):
        shared = concept_page(["record: shared-decision"])
        base = {self.FIXTURE_PAGE: shared, "docs/concepts/second-page.md": shared}
        rows = {
            "the base: a decision on two pages, and an orphan on none": ({}, "- record: shared-decision"),
            "a slug in prose, outside a list line": (
                {self.FIXTURE_PAGE: shared.replace("## Members\n\n", "## Members\n\nAlso see orphan-decision.\n\n")},
                "Also see orphan-decision."),
            "a case-different slug": (
                {self.FIXTURE_PAGE: concept_page(["record: shared-decision", "record: Orphan-Decision"])},
                "- record: Orphan-Decision"),
            "a member in a fenced code block": (
                {self.FIXTURE_PAGE: shared.replace("## Members\n\n", "## Members\n\n```\n- record: orphan-decision\n```\n\n")},
                "```\n- record: orphan-decision\n```"),
            "a member of a README under docs/concepts": (
                {"docs/concepts/README.md": concept_page(["record: orphan-decision"])},
                "- record: orphan-decision"),
            "a ruling member with the orphan's slug": (
                {self.FIXTURE_PAGE: concept_page(["record: shared-decision", "ruling: orphan-decision"])},
                "- ruling: orphan-decision"),
        }
        decisions = {"shared-decision": concept_decision([MERGE_BULLET]), "orphan-decision": concept_decision([GREEN_BULLET])}
        for name, (changed, form) in rows.items():
            with self.subTest(name):
                pages = dict(base)
                pages.update(changed)
                root = self.decisions_store(pages, decisions)
                on_disk = "".join(read(os.path.join(root, *rel.split("/"))) for rel in pages)
                self.assertIn(form, on_disk, "scope: the row's form %r should be on disk in the fixture's pages, or the row names nothing (files %r)" % (form, sorted(pages)))
                code, out = self.cli(root, "--check")
                self.assertNotIn("is stale", out, "scope: the pages are fresh, so the check fails on the decision alone (stdout %r)" % out)
                self.assertEqual(code, 1, "--concepts --check with a decision on no page should exit 1, got %d (stdout %r)" % (code, out))
                self.assertIn("decision orphan-decision is a member of no concept page", out, "--concepts --check should name the decision on no page, got %r" % out)
                self.assertNotIn("shared-decision", out, "a decision on two pages is on a page, so the check should not name it (stdout %r)" % out)
                code, out, err = generator(root, "--decisions-listed")
                self.assertEqual(code, 1, "--decisions-listed with a decision on no page should exit 1, got %d (output %r)" % (code, out + err))
                self.assertIn("decision orphan-decision is a member of no concept page", out + err, "--decisions-listed should name the decision on no page, got %r" % (out + err))
                self.assertNotIn("shared-decision", out + err, "a decision on two pages is on a page, so --decisions-listed should not name it (output %r)" % (out + err))

    # CI runs the plain check (checks.yml), which reaches the same decision check as --concepts --check does.
    def test_plain_check_exits_1_and_names_a_decision_on_no_page(self):
        root = self.decisions_store({self.FIXTURE_PAGE: concept_page(["ruling: r-one"])},
                                    {"orphan-decision": concept_decision([MERGE_BULLET])})
        self.assertEqual(generator(root)[0], 0, "scope: the plain write should write the records page")
        code, out, err = generator(root, "--check")
        self.assertNotIn("is stale", out + err, "scope: the pages and the records page are fresh, so the check fails on the decision alone (output %r)" % (out + err))
        self.assertEqual(code, 1, "plain --check with a decision on no page should exit 1, got %d (output %r)" % (code, out + err))
        self.assertIn("orphan-decision", out + err, "plain --check should name the decision on no page, got %r" % (out + err))

    # Read C is opt-in: a repo that keeps no concept page is not checked for the index, under any of the three checks (--concepts --check, the plain check, --decisions-listed).
    def test_a_repo_with_decisions_and_no_concept_page_passes_both_checks(self):
        rows = {
            "no docs/concepts folder": {".claude/layout-extras.json": ROLLED_OUT_EXTRAS,
                                        "docs/decisions/lonely-decision.md": concept_decision([MERGE_BULLET])},
            "docs/concepts holds only its README": {".claude/layout-extras.json": ROLLED_OUT_EXTRAS,
                                                    "docs/decisions/lonely-decision.md": concept_decision([MERGE_BULLET]),
                                                    "docs/concepts/README.md": "# Concepts\n\nHand-written.\n"},
            "unrolled decisions folder": {"decisions/lonely-decision.md": concept_decision([MERGE_BULLET])},
        }
        for name, files in rows.items():
            with self.subTest(name):
                root = self.store_repo(files, [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
                self.assertEqual(self.cli(root)[0], 0, "scope: --concepts should write nothing and exit 0 with no concept page")
                code, out = self.cli(root, "--check")
                self.assertEqual(code, 0, "--concepts --check with decisions and no concept page should exit 0, got %d (stdout %r)" % (code, out))
                self.assertEqual(generator(root)[0], 0, "scope: the plain write should write the records page")
                code, out, err = generator(root, "--check")
                self.assertEqual(code, 0, "plain --check with decisions and no concept page should exit 0, got %d (output %r)" % (code, out + err))
                code, out, err = generator(root, "--decisions-listed")
                self.assertEqual(code, 0, "--decisions-listed with no concept page should exit 0, got %d (output %r)" % (code, out + err))

    def test_concepts_rewrites_only_the_block(self):
        tail = "Tail text the rewrite must keep.\n"
        text = concept_page(["ruling: r-one"], block="STALE JUNK\n", tail=tail)
        root = self.store_repo({self.FIXTURE_PAGE: text}, [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
        path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
        code, out = self.cli(root)
        self.assertEqual(code, 0, "--concepts should rewrite the block and exit 0, got %d (stdout %r)" % (code, out))
        after = read(path)
        self.assertTrue(after.startswith(text[:text.index(CONCEPT_BEGIN)] + CONCEPT_BEGIN), "the bytes before the begin marker changed")
        self.assertTrue(after.endswith(text[text.index(CONCEPT_END):]), "the bytes from the end marker on changed")
        self.assertNotIn("STALE JUNK", after, "the stale block should be replaced")
        self.assertEqual(self.generated(after), [concept_line("owner", AT, "Ruling one.", "store r-one")],
                         "the block should hold the regenerated line")
        code, _out = self.cli(root, "--check")
        self.assertEqual(code, 0, "the page that --concepts just wrote should check clean, got %d" % code)

    def raw(self, path):
        """The bytes of the file at `path`."""
        with open(path, "rb") as handle:
            return handle.read()

    # The store stamp moves with the store tip. A page whose rulings lines did not change keeps its bytes, old stamp included.
    def test_concepts_keeps_the_bytes_of_a_page_whose_rulings_did_not_change_when_the_store_tip_moved(self):
        root = self.store_repo({self.FIXTURE_PAGE: concept_page(["ruling: r-one"])},
                               [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
        path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
        built = self.head(root)
        self.assertEqual(self.cli(root)[0], 0, "--concepts should write the page at the first store commit")
        before = self.raw(path)
        self.assertIn(("\n" + self.built_from(built) + "\n").encode("utf-8"), before,
                      "scope: the page must record the first store commit: %r" % before)
        moved = self.add_store_commit(root, [concept_entry("r-two", AT, "Ruling two.", quote="Ruling two.")])
        self.assertEqual(hook_catalog.ruled_store.store_commit(root), moved, "scope: the store tip must move to the new commit")
        self.assertNotEqual(moved, built, "scope: the new store commit must differ from the page's commit")
        code, out = self.cli(root)
        self.assertEqual(code, 0, "--concepts should exit 0 on the moved store, got %d (stdout %r)" % (code, out))
        after = self.raw(path)
        changed = sorted(set(after.decode("utf-8").splitlines()) ^ set(before.decode("utf-8").splitlines()))
        self.assertEqual(after, before, "the store tip moved and ruling r-one did not, so the page should keep its bytes; "
                         "the write changed these lines: %r" % changed)
        code, out = self.cli_text(root, "--check")
        self.assertEqual(code, 0, "a page with current rulings and an old store stamp should pass --check, got %d (output %r)" % (code, out))

    def test_concepts_keeps_the_bytes_of_an_old_form_page_with_no_records_line_when_its_rulings_did_not_change(self):
        """An old-form page has no records line, but its rulings lines are current. A write must keep its bytes."""
        root, sha = self.records_repo(page=concept_page(["ruling: r-one", "record: concept-decision"]))
        path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
        self.assertEqual(self.cli(root)[0], 0, "--concepts should write the page at the first commit")
        old = read(path).replace(self.built_records(sha) + "\n\n", "")
        self.assertNotIn(self.built_records(sha), old, "scope: the old form must carry no records line")
        put(root, self.FIXTURE_PAGE, old)
        before = self.raw(path)
        code, out = self.cli(root)
        self.assertEqual(code, 0, "--concepts should exit 0 on the old-form page, got %d (stdout %r)" % (code, out))
        after = self.raw(path)
        changed = sorted(set(after.decode("utf-8").splitlines()) ^ set(before.decode("utf-8").splitlines()))
        self.assertEqual(after, before, "the rulings did not change, so the page should keep its bytes; "
                         "the write changed these lines: %r" % changed)
        code, out = self.cli_text(root, "--check")
        self.assertEqual(code, 0, "an old-form page with current rulings should pass --check, got %d (output %r)" % (code, out))

    def test_concepts_writes_a_page_missing_only_its_store_line_since_check_needs_that_line(self):
        """The control: a page whose only missing stamp is the store line is written, because --check fails it without that line."""
        root = self.store_repo({self.FIXTURE_PAGE: concept_page(["ruling: r-one"])},
                               [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
        path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
        sha = self.head(root)
        self.assertEqual(self.cli(root)[0], 0, "--concepts should write the page")
        full = read(path)
        self.assertIn("\n" + self.built_from(sha) + "\n", full, "scope: the written page must carry its store line")
        bare = full.replace(self.built_from(sha) + "\n\n", "")
        self.assertNotIn(self.built_from(sha), bare, "scope: the page must lack its store line")
        put(root, self.FIXTURE_PAGE, bare)
        code, out = self.cli_text(root, "--check")
        self.assertNotEqual(code, 0, "scope: --check must fail a page with no store line, got %d (output %r)" % (code, out))
        self.assertIn("records no store commit", out, "scope: --check must name the missing store line, got %r" % out)
        self.assertEqual(self.cli(root)[0], 0, "--concepts should write a page that lacks only its store line")
        self.assertEqual(read(path), full, "--concepts should restore the store line and change nothing else")
        code, out = self.cli_text(root, "--check")
        self.assertEqual(code, 0, "a page with its store line restored should pass --check, got %d (output %r)" % (code, out))

    def test_concept_check_fails_a_hand_edit_of_a_page_built_from_its_recorded_commit(self):
        root = self.store_repo({self.FIXTURE_PAGE: concept_page(["ruling: r-one"])},
                               [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
        path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
        sha = self.head(root)
        self.assertEqual(self.cli(root)[0], 0, "--concepts should write the page")
        page = read(path)
        self.assertIn("\n" + self.built_from(sha) + "\n", page, "the written page does not record the store commit it was built from")
        code, out = self.cli_text(root, "--check")
        self.assertEqual(code, 0, "a page built from its recorded commit should check clean, got %d (output %r)" % (code, out))
        edited = page.replace('"Ruling one."', '"Ruling one, edited by hand."')
        self.assertNotEqual(edited, page, "scope: the hand edit changed nothing")
        put(root, self.FIXTURE_PAGE, edited)
        code, out = self.cli_text(root, "--check")
        self.assertNotEqual(code, 0, "a hand edit should fail --check, got %d (output %r)" % (code, out))
        self.assertIn(self.FIXTURE_PAGE, out, "--check should name the edited page, got %r" % out)
        self.assertEqual(read(path), edited, "--check should leave the page's bytes alone")

    def test_concept_check_exits_0_with_a_note_when_the_store_tip_moved_past_the_recorded_commit(self):
        root = self.store_repo({self.FIXTURE_PAGE: concept_page(["ruling: r-one", "ruling: r-two"])},
                               [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
        path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
        sha = self.head(root)
        self.assertEqual(self.cli(root)[0], 0, "--concepts should write the page")
        self.assertIn("\n" + self.built_from(sha) + "\n", read(path), "the written page does not record the store commit it was built from")
        self.add_store_commit(root, [concept_entry("r-two", AT, "Ruling two.", quote="Ruling two.")])
        code, out = self.cli_text(root, "--check")
        self.assertEqual(code, 0, "a page built from an older store commit should pass --check, got %d (output %r)" % (code, out))
        self.assertIn(self.FIXTURE_PAGE, out, "the note should name the page: %r" % out)
        self.assertIn("python3 lint/hook_catalog.py --concepts", out, "the note should name the regenerate command: %r" % out)

    def test_concept_check_fails_a_page_with_no_recorded_store_commit(self):
        block = concept_line("owner", AT, "Ruling one.", "store r-one") + "\n"
        root = self.store_repo({self.FIXTURE_PAGE: concept_page(["ruling: r-one"], block=block)},
                               [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
        code, out = self.cli_text(root, "--check")
        self.assertNotEqual(code, 0, "a page with no recorded store commit should fail --check, got %d (output %r)" % (code, out))

    def test_concept_check_prints_unknown_and_fails_on_an_unreadable_recorded_commit(self):
        block = concept_line("owner", AT, "Ruling one.", "store r-one") + "\n" + self.built_from("1" * 40) + "\n"
        root = self.store_repo({self.FIXTURE_PAGE: concept_page(["ruling: r-one"], block=block)},
                               [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
        code, out = self.cli_text(root, "--check")
        self.assertNotEqual(code, 0, "an unreadable recorded store commit should fail --check, got %d (output %r)" % (code, out))
        self.assertIn("unknown", out, "--check should print unknown for an unreadable recorded store commit: %r" % out)

    # The fetch cases. The clone holds the page and no store commit, so the page's recorded commit is readable only
    # once the check has fetched origin roadmap. Each origin is a bare fixture repo; no case reads the real origin.
    EXIT_UNKNOWN = hook_catalog.ruled_store.EXIT_UNKNOWN

    def origin_at(self, store, sha):
        """A bare repo cloned from `store` whose refs/heads/roadmap is `sha`: the origin a fixture clone fetches from."""
        bare = os.path.join(self.tree({}), "origin.git")
        self.git(self.run_dir, "clone", "-q", "--bare", store, bare)
        self.git(bare, "update-ref", "refs/heads/roadmap", sha)
        return bare

    def page_clone(self, page, origin):
        """A fixture repo that holds `page` and no store commit, with `origin` as its origin and no origin/roadmap ref."""
        clone = self.tree({self.FIXTURE_PAGE: page})
        self.git(clone, "init", "-q")
        self.git(clone, "remote", "add", "origin", origin)
        return clone

    def published(self):
        """(store, commit, page): a store repo with its concept page written at its tip, the tip's sha, and the page's text."""
        store = self.store_repo({self.FIXTURE_PAGE: concept_page(["ruling: r-one"])},
                                [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
        self.assertEqual(self.cli(store)[0], 0, "--concepts should write the page on the store repo")
        commit = self.head(store)
        page = read(os.path.join(store, *self.FIXTURE_PAGE.split("/")))
        self.assertIn("\n" + self.built_from(commit) + "\n", page, "the written page does not record its store commit")
        return store, commit, page

    def test_plain_check_fetches_origin_roadmap_for_a_recorded_commit_the_clone_lacks(self):
        store, commit, page = self.published()
        origin = self.origin_at(store, commit)
        clone = self.page_clone(page, origin)
        self.assertIsNone(hook_catalog.ruled_store.store_commit(clone, commit), "scope: the clone already holds the recorded commit")
        self.assertEqual(hook_catalog.ruled_store.store_commit(origin, commit), commit, "scope: the origin lacks the recorded commit")
        code, out, err = generator(clone, "--check")
        self.assertEqual(code, 0, "plain --check should fetch origin roadmap and exit 0 on a fresh page, got %d (output %r)" % (code, out + err))
        self.assertEqual(hook_catalog.ruled_store.store_commit(clone), commit, "the fetch should leave origin/roadmap at the recorded commit")

    def test_plain_check_stays_unknown_when_origin_roadmap_also_lacks_the_recorded_commit(self):
        _store, commit, page = self.published()
        other = self.store_repo({}, [concept_entry("r-two", AT, "Ruling two.", quote="Ruling two.")])
        origin = self.origin_at(other, self.head(other))
        clone = self.page_clone(page, origin)
        self.assertIsNone(hook_catalog.ruled_store.store_commit(clone, commit), "scope: the clone already holds the recorded commit")
        self.assertIsNone(hook_catalog.ruled_store.store_commit(origin, commit), "scope: the origin already holds the recorded commit")
        code, out, err = generator(clone, "--check")
        self.assertEqual(code, self.EXIT_UNKNOWN, "a recorded commit the origin also lacks should exit unknown, got %d (output %r)" % (code, out + err))
        self.assertIn("%s records store commit %s" % (self.FIXTURE_PAGE, commit), out + err, "the unknown line should name the page and the commit: %r" % (out + err))

    def test_plain_check_stays_unknown_when_the_fetch_fails(self):
        _store, commit, page = self.published()
        origin = os.path.join(self.tree({}), "gone.git")  # no repo at this path, so the fetch fails
        clone = self.page_clone(page, origin)
        self.assertIsNone(hook_catalog.ruled_store.store_commit(clone, commit), "scope: the clone already holds the recorded commit")
        code, out, err = generator(clone, "--check")
        self.assertEqual(code, self.EXIT_UNKNOWN, "a failed fetch should leave the recorded commit unknown, got %d (output %r)" % (code, out + err))
        self.assertIn("%s records store commit %s" % (self.FIXTURE_PAGE, commit), out + err, "the unknown line should name the page and the commit: %r" % (out + err))

    def test_records_only_check_runs_no_concept_check_on_a_stale_page(self):
        root, _commit, page = self.published()
        put(root, self.FIXTURE_PAGE, page.replace('"Ruling one."', '"Ruling one, edited by hand."'))
        code, out = self.cli(root, "--check")
        self.assertEqual(code, 1, "scope: --concepts --check should fail the stale page, got %d (stdout %r)" % (code, out))
        code, out, err = generator(root, "--records-only", "--check")
        self.assertEqual(code, 0, "--records-only --check should check docs/records.md alone, so a stale concept page passes, got %d (output %r)" % (code, out + err))

    def test_concept_unknown_with_a_catalog_failure_exits_with_the_unknown_code(self):
        # A present, tracked, stale records page is a page failure that still stands. A missing page passes (ruled 23:16 CST Dec 4, 2026, slice A).
        block = concept_line("owner", AT, "Ruling one.", "store r-one") + "\n" + self.built_from("1" * 40) + "\n"
        root = self.store_repo({self.FIXTURE_PAGE: concept_page(["ruling: r-one"], block=block), "debts/gap-one.md": DEBT,
                                "docs/records.md": "# stale copy\n"},
                               [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
        code, out = self.cli(root, "--check")
        self.assertEqual(code, self.EXIT_UNKNOWN, "scope: --concepts --check should exit unknown on the unreadable commit, got %d (stdout %r)" % (code, out))
        code, out, err = generator(root, "--records-only", "--check")
        self.assertEqual(code, 1, "scope: --records-only --check should fail on the stale records page, got %d (output %r)" % (code, out + err))
        code, out, err = generator(root, "--check")
        self.assertEqual(code, self.EXIT_UNKNOWN, "plain --check should exit unknown, not the catalog's 1, got %d (output %r)" % (code, out + err))

    # The records commit: a page's second built line, beside the store line. It names the commit the member records were
    # read from, so an edit to a record after the build does not turn the page red. The line's text is pinned here, not
    # read from hook_catalog, so a generator without the line fails an assert, never an AttributeError.
    RECORD = "docs/decisions/concept-decision.md"
    RECORD_TEXT = concept_decision(bullets=(MERGE_BULLET,))
    RECORD_LINE = '- record, 2026-11-20: "%s" %s concept-decision, no step' % (MERGE_HEAD, DASH)

    def built_records(self, sha):
        return "Built from records commit %s" % sha

    def header(self, store_sha, records_sha):
        """The built lines of a block as a generated block holds them: the store line, a blank line, the records line, a blank line."""
        return self.built_from(store_sha) + "\n\n" + self.built_records(records_sha) + "\n\n"

    def hand_page(self, store_sha, records_sha, line=RECORD_LINE):
        """A page whose block holds both built lines and one record line, written by the case rather than by --concepts."""
        return concept_page(["record: concept-decision"], block=self.header(store_sha, records_sha) + line + "\n")

    def records_repo(self, page=None, record=RECORD_TEXT):
        """(root, sha): a fixture repo whose HEAD holds the page and the record, with origin/roadmap at that HEAD."""
        files = {self.FIXTURE_PAGE: concept_page(["record: concept-decision"]) if page is None else page, self.RECORD: record}
        root = self.store_repo(files, [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
        return root, self.head(root)

    def test_concepts_writes_the_records_commit_beside_the_store_commit(self):
        root, store = self.records_repo()
        records = self.add_store_commit(root, [], files={self.RECORD: concept_decision(bullets=(MERGE_BULLET, GREEN_BULLET))}, move_store=False)
        self.assertNotEqual(records, store, "scope: the record files must sit in a later commit than the store commit")
        self.assertEqual(hook_catalog.ruled_store.store_commit(root), store, "scope: the store ref must stay at its first commit")
        code, out = self.cli(root)
        self.assertEqual(code, 0, "--concepts should write the page, got %d (stdout %r)" % (code, out))
        page = read(os.path.join(root, *self.FIXTURE_PAGE.split("/")))
        self.assertIn("\n" + self.built_from(store) + "\n", page, "the page does not record the store commit: %r" % page)
        self.assertIn("\n" + self.built_records(records) + "\n", page,
                      "the page does not record the commit its record files were read from (%s): %r" % (records, page))
        code, out = self.cli_text(root, "--check")
        self.assertEqual(code, 0, "the page that --concepts just wrote should check clean, got %d (output %r)" % (code, out))

    def test_concept_check_keeps_a_page_green_when_a_member_record_is_edited_after_the_build(self):
        root, sha = self.records_repo()
        path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
        put(root, self.FIXTURE_PAGE, self.hand_page(sha, sha))
        before = read(path)
        self.assertIn("\n" + self.built_records(sha) + "\n", before, "scope: the page must carry its records commit line")
        edited = self.RECORD_TEXT.replace(MERGE_HEAD, "Merge alone, edited on the working tree after the build")
        self.assertNotEqual(edited, self.RECORD_TEXT, "scope: the record edit changed nothing")
        put(root, self.RECORD, edited)
        self.assertEqual(hook_catalog.ruled_store.store_commit(root), sha, "scope: the store tip did not move, so any note is the records note")
        code, out = self.cli_text(root, "--check")
        self.assertEqual(code, 0, "an uncommitted edit to a member record should only note the move, not turn the page red: got %d (output %r)" % (code, out))
        self.assertIn(self.FIXTURE_PAGE, out, "the note should name the page: %r" % out)
        self.assertIn("records", out, "the note should say the records moved: %r" % out)
        self.assertIn("python3 lint/hook_catalog.py --concepts", out, "the note should name the regenerate command: %r" % out)
        self.assertEqual(read(path), before, "--check should leave the page's bytes alone")

    def test_concept_check_fails_a_hand_edit_of_a_record_line_under_a_held_records_commit(self):
        root, sha = self.records_repo()
        path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
        page = self.hand_page(sha, sha)
        put(root, self.FIXTURE_PAGE, page)
        code, out = self.cli_text(root, "--check")
        self.assertEqual(code, 0, "a page built from its records commit should check clean before any edit, got %d (output %r)" % (code, out))
        edited = page.replace(MERGE_HEAD, "Hand-edited head")
        self.assertNotEqual(edited, page, "scope: the hand edit changed nothing")
        put(root, self.FIXTURE_PAGE, edited)
        code, out = self.cli_text(root, "--check")
        self.assertNotEqual(code, 0, "a hand edit of a record line should fail --check under a held records commit, got %d (output %r)" % (code, out))
        self.assertIn(self.FIXTURE_PAGE, out, "--check should name the edited page, got %r" % out)
        self.assertEqual(read(path), edited, "--check should leave the page's bytes alone")

    def test_concept_check_exits_unknown_when_the_recorded_records_commit_is_missing(self):
        root, sha = self.records_repo()
        missing = "1" * 40
        self.assertEqual(hook_catalog.ruled_store.store_commit(root, sha), sha, "scope: the store commit must read, so the records commit is what fails")
        self.assertIsNone(hook_catalog.ruled_store.store_commit(root, missing), "scope: the records commit must be missing from the fixture repo")
        put(root, self.FIXTURE_PAGE, self.hand_page(sha, missing))
        code, out = self.cli_text(root, "--check")
        self.assertEqual(code, self.EXIT_UNKNOWN, "a records commit git cannot read should exit unknown (%d), got %d (output %r)" % (self.EXIT_UNKNOWN, code, out))
        self.assertIn("unknown", out, "--check should print unknown for the records commit: %r" % out)
        self.assertIn(missing, out, "the unknown line should name the records commit %s: %r" % (missing, out))
        self.assertIn(self.FIXTURE_PAGE, out, "the unknown line should name the page: %r" % out)

    def test_concept_check_of_an_old_form_page_with_no_records_line_reads_the_live_records(self):
        """The control: a page with no records line checks against the live files, as it did before the line existed."""
        root, sha = self.records_repo()
        path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
        self.assertEqual(self.cli(root)[0], 0, "--concepts should write the page")
        old = read(path).replace(self.built_records(sha) + "\n\n", "")
        self.assertNotIn(self.built_records(sha), old, "scope: the old form must carry no records line")
        put(root, self.FIXTURE_PAGE, old)
        code, out = self.cli_text(root, "--check")
        self.assertEqual(code, 0, "an old-form page with no records line should check clean against the live records, got %d (output %r)" % (code, out))
        put(root, self.RECORD, self.RECORD_TEXT.replace(MERGE_HEAD, "Live edit to the record"))
        code, out = self.cli_text(root, "--check")
        self.assertEqual(code, 1, "an old-form page should go stale on a live record edit, got %d (output %r)" % (code, out))
        self.assertIn(self.FIXTURE_PAGE, out, "--check should name the stale page: %r" % out)

    def test_concepts_refuses_to_write_while_a_listed_record_has_uncommitted_edits(self):
        """A member record with uncommitted edits stops the write: no page is written, since HEAD would not hold what it reads."""
        root, _sha = self.records_repo()
        path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
        before = read(path)
        put(root, self.RECORD, self.RECORD_TEXT.replace(MERGE_HEAD, "Uncommitted edit to a listed record"))
        self.assertEqual(hook_catalog.ruled_store.uncommitted_paths(root, ["docs/decisions"]), [self.RECORD],
                         "scope: the listed record must be the only uncommitted file")
        code, out = self.cli(root)
        self.assertEqual(code, 1, "--concepts should refuse with exit 1 while a listed record has uncommitted edits, got %d (stdout %r)" % (code, out))
        self.assertEqual(read(path), before, "--concepts should write no page while a listed record has uncommitted edits")

    def test_concepts_writes_when_the_only_uncommitted_record_is_one_no_page_lists(self):
        """Only a record that no page lists has uncommitted edits: no page reads it, so the write goes ahead."""
        unlisted = "docs/decisions/unlisted-decision.md"
        root = self.store_repo({self.FIXTURE_PAGE: concept_page(["record: concept-decision"]), self.RECORD: self.RECORD_TEXT,
                                unlisted: concept_decision(bullets=(GREEN_BULLET,))},
                               [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
        path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
        put(root, unlisted, concept_decision(bullets=(GREEN_BULLET,)).replace(GREEN_HEAD, "Uncommitted edit to an unlisted record"))
        self.assertEqual(hook_catalog.ruled_store.uncommitted_paths(root, ["docs/decisions"]), [unlisted],
                         "scope: the unlisted record must be the only uncommitted file")
        code, out = self.cli_text(root)
        self.assertEqual(code, 0, "--concepts should write when no page lists the record with uncommitted edits, got %d (output %r)" % (code, out))
        self.assertNotIn("STALE JUNK", read(path), "--concepts should rewrite the page's block")

    def git_rc(self, root, *args):
        """The exit code of one git start in the fixture repo `root`, run the way self.git runs it, without a check."""
        env = {key: value for key, value in os.environ.items() if key not in hook_catalog.ruled_store.STRIPPED}
        return subprocess.run(["git", "-C", root, *args], env=env, capture_output=True, timeout=60).returncode

    def drop_loose(self, root, obj, what):
        """Remove the loose object `obj` of the fixture repo `root`; `what` names it in a scope message. Git writes loose
        objects read-only, which Windows will not let os.remove take."""
        loose = os.path.join(root, ".git", "objects", obj[:2], obj[2:])
        self.assertTrue(os.path.isfile(loose), "scope: %s must be a loose object this case can remove" % what)
        os.chmod(loose, 0o666)
        os.remove(loose)

    def drop_tree(self, root, commit):
        """Remove the loose root tree of `commit`: git still reads the commit, but cannot read the files it holds."""
        tree = self.git_out(root, "rev-parse", commit + "^{tree}")
        self.drop_loose(root, tree, "the root tree")
        self.assertNotEqual(self.git_rc(root, "cat-file", "-e", tree), 0, "scope: the root tree must be unreadable after the removal")

    def test_concept_check_stays_green_when_a_member_record_is_committed_after_the_build(self):
        """A record committed after the build, with a clean tree: the page reads the records commit it recorded, so --check
        passes with the records note. A read at HEAD would turn the page red."""
        root, built = self.records_repo()
        path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
        self.assertEqual(self.cli(root)[0], 0, "--concepts should build the page at the first commit")
        later = self.add_store_commit(root, [], files={self.RECORD: concept_decision(bullets=(MERGE_BULLET, GREEN_BULLET))}, move_store=False)
        self.assertNotEqual(later, built, "scope: the record must be committed after the build")
        self.assertEqual(self.git_out(root, "status", "--porcelain"), "", "scope: the tree must be clean")
        self.assertIn("\n" + self.built_records(built) + "\n", read(path), "scope: the page must record the commit it was built at")
        before = read(path)
        code, out = self.cli_text(root, "--check")
        self.assertEqual(code, 0, "a record committed after the build should leave the page green, got %d (output %r)" % (code, out))
        self.assertIn(self.FIXTURE_PAGE, out, "the records note should name the page: %r" % out)
        self.assertIn("records", out, "the records note should say the records moved: %r" % out)
        self.assertEqual(read(path), before, "--check should leave the page's bytes alone")

    def test_concept_check_exits_unknown_when_git_cannot_read_the_recorded_records_commit(self):
        """The records commit is there, but git cannot read its files: not an absent file. The check says unknown (exit 3),
        never stale (exit 1)."""
        root, _first = self.records_repo()
        path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
        records = self.add_store_commit(root, [], files={self.RECORD: concept_decision(bullets=(MERGE_BULLET, GREEN_BULLET))}, move_store=False)
        self.assertEqual(self.cli(root)[0], 0, "--concepts should build the page at the records commit")
        self.assertIn("\n" + self.built_records(records) + "\n", read(path), "scope: the page must record the records commit")
        self.drop_tree(root, records)
        code, out = self.cli_text(root, "--check")
        self.assertEqual(code, self.EXIT_UNKNOWN, "a records commit git cannot read should exit unknown (%d), not stale, got %d (output %r)"
                         % (self.EXIT_UNKNOWN, code, out))
        self.assertIn("unknown", out, "--check should print unknown for the records commit: %r" % out)
        self.assertIn(self.FIXTURE_PAGE, out, "the unknown line should name the page: %r" % out)

    def test_concepts_writes_when_a_glob_slug_matches_only_an_unrelated_dirty_record(self):
        """A member slug is one literal name, never a glob: `*` names no file, so a dirty record that the glob would match
        does not stop the write."""
        unlisted = "docs/decisions/unlisted-decision.md"
        root = self.store_repo({self.FIXTURE_PAGE: concept_page(["record: *"]), self.RECORD: self.RECORD_TEXT,
                                unlisted: concept_decision(bullets=(GREEN_BULLET,))},
                               [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
        path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
        put(root, unlisted, concept_decision(bullets=(GREEN_BULLET,)).replace(GREEN_HEAD, "Uncommitted edit to an unlisted record"))
        self.assertEqual(hook_catalog.ruled_store.uncommitted_paths(root, ["docs/decisions"]), [unlisted],
                         "scope: the unrelated record must be the only uncommitted file")
        code, out = self.cli_text(root)
        self.assertEqual(code, 0, "a glob slug should not match an unrelated dirty record, so --concepts should write, got %d (output %r)" % (code, out))
        self.assertNotIn("STALE JUNK", read(path), "--concepts should rewrite the page's block")

    # The records commit is per page: the newest commit that touched one of that page's own member records. A commit that
    # touches no member leaves the page's bytes alone. A page with no record member writes no records line: no record
    # bytes depend on it, and a line naming HEAD or a docs/decisions commit would move with every unrelated commit.
    OTHER_FILE = "docs/unrelated.md"
    SECOND_RECORD = "docs/decisions/second-decision.md"

    def member_commit(self, root, *paths):
        """The newest commit that touched one of `paths`: the records commit a page built from those member records names."""
        return self.git_out(root, "log", "-1", "--format=%H", "--", *paths)

    def unrelated_commit(self, root):
        """One commit on HEAD that touches no record and no store file, so the store tip stays where it was."""
        return self.add_store_commit(root, [], files={self.OTHER_FILE: "Unrelated note.\n"}, move_store=False)

    def test_concepts_records_commit_stays_put_when_a_commit_touches_no_member_record(self):
        root, built = self.records_repo()
        path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
        self.assertEqual(self.cli(root)[0], 0, "--concepts should write the page at the first commit")
        before = read(path)
        self.assertIn("\n" + self.built_records(built) + "\n", before, "scope: the page must record the first commit: %r" % before)
        later = self.unrelated_commit(root)
        self.assertEqual(self.head(root), later, "scope: HEAD must move to the unrelated commit")
        self.assertEqual(self.member_commit(root, self.RECORD), built, "scope: no commit after the first touched the member record")
        self.assertEqual(hook_catalog.ruled_store.store_commit(root), built, "scope: the store tip must not move")
        code, out = self.cli(root)
        self.assertEqual(code, 0, "--concepts should regenerate the page, got %d (stdout %r)" % (code, out))
        self.assertEqual(read(path), before, "a commit that touches no member record should leave the page byte-identical: "
                         "the records line moved to HEAD %s, not stayed at %s" % (later, built))

    def test_concepts_records_commit_moves_to_the_commit_that_edits_a_member_record(self):
        root, built = self.records_repo()
        path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
        self.assertEqual(self.cli(root)[0], 0, "--concepts should write the page at the first commit")
        edited = self.add_store_commit(root, [], files={self.RECORD: concept_decision(bullets=(MERGE_BULLET, GREEN_BULLET))}, move_store=False)
        later = self.unrelated_commit(root)
        self.assertNotEqual(edited, built, "scope: the record edit must sit in a later commit than the first")
        self.assertEqual(self.member_commit(root, self.RECORD), edited, "scope: the record edit must be the newest commit that touched it")
        self.assertEqual(self.head(root), later, "scope: HEAD must sit past the record edit")
        code, out = self.cli(root)
        self.assertEqual(code, 0, "--concepts should regenerate the page, got %d (stdout %r)" % (code, out))
        page = read(path)
        self.assertIn("\n" + self.built_records(edited) + "\n", page,
                      "the page must name the commit that edited its member record (%s), not HEAD (%s): %r" % (edited, later, page))

    def test_concepts_records_commit_follows_the_newest_touch_of_any_member_of_the_page(self):
        root = self.store_repo({self.FIXTURE_PAGE: concept_page(["record: concept-decision", "record: second-decision"]),
                                self.RECORD: self.RECORD_TEXT, self.SECOND_RECORD: concept_decision(bullets=(GREEN_BULLET,))},
                               [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
        path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
        self.assertEqual(self.cli(root)[0], 0, "--concepts should write the page at the first commit")
        edited = self.add_store_commit(root, [], files={self.SECOND_RECORD: concept_decision(bullets=(GREEN_BULLET, MERGE_BULLET))}, move_store=False)
        later = self.unrelated_commit(root)
        self.assertEqual(self.member_commit(root, self.RECORD, self.SECOND_RECORD), edited,
                         "scope: the second member's edit must be the newest touch of the page's members")
        code, out = self.cli(root)
        self.assertEqual(code, 0, "--concepts should regenerate the page, got %d (stdout %r)" % (code, out))
        self.assertIn("\n" + self.built_records(edited) + "\n", read(path),
                      "the page must name the newest touch of any of its members (%s), not HEAD (%s)" % (edited, later))

    def test_concepts_writes_no_records_line_on_a_page_with_no_record_members(self):
        root = self.store_repo({self.FIXTURE_PAGE: concept_page(["ruling: r-one"])},
                               [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
        path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
        store = self.head(root)
        self.assertEqual(self.cli(root)[0], 0, "--concepts should write the page")
        page = read(path)
        self.assertIn("\n" + self.built_from(store) + "\n", page, "scope: the page must record the store commit: %r" % page)
        self.assertNotIn("Built from records commit", page, "a page with no record members should write no records line: %r" % page)
        later = self.unrelated_commit(root)
        self.assertEqual(self.head(root), later, "scope: HEAD must move to the unrelated commit")
        self.assertEqual(self.cli(root)[0], 0, "--concepts should regenerate the page")
        self.assertEqual(read(path), page, "a commit that touches no member record should leave a ruling-only page byte-identical")

    def test_concept_check_passes_a_regenerated_page_that_names_its_member_commit_not_head(self):
        root, built = self.records_repo()
        path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
        self.assertEqual(self.cli(root)[0], 0, "--concepts should write the page at the first commit")
        later = self.unrelated_commit(root)
        self.assertNotEqual(later, built, "scope: HEAD must move past the member commit")
        self.assertEqual(self.member_commit(root, self.RECORD), built, "scope: the member commit must trail HEAD")
        self.assertEqual(self.cli(root)[0], 0, "--concepts should regenerate the page")
        self.assertIn("\n" + self.built_records(built) + "\n", read(path),
                      "the page must name its member commit (%s), not HEAD (%s)" % (built, later))
        code, out = self.cli_text(root, "--check")
        self.assertEqual(code, 0, "a page built at its member commit should check clean, got %d (output %r)" % (code, out))

    def test_concept_check_fails_a_hand_edit_of_a_page_whose_member_commit_trails_head(self):
        """The control: a page built at its member commit, with HEAD past it, checks clean and then fails a hand edit."""
        root, built = self.records_repo()
        path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
        self.assertEqual(self.cli(root)[0], 0, "--concepts should write the page at the first commit")
        later = self.unrelated_commit(root)
        self.assertEqual(self.member_commit(root, self.RECORD), built, "scope: the member commit must trail HEAD (%s)" % later)
        code, out = self.cli_text(root, "--check")
        self.assertEqual(code, 0, "a page built at its member commit should check clean, got %d (output %r)" % (code, out))
        page = read(path)
        edited = page.replace(MERGE_HEAD, "Hand-edited head")
        self.assertNotEqual(edited, page, "scope: the hand edit changed nothing")
        put(root, self.FIXTURE_PAGE, edited)
        code, out = self.cli_text(root, "--check")
        self.assertNotEqual(code, 0, "a hand edit of a record line should fail --check, got %d (output %r)" % (code, out))
        self.assertIn(self.FIXTURE_PAGE, out, "--check should name the edited page: %r" % out)

    def test_each_page_records_its_own_members_commit_so_an_edit_to_one_page_moves_only_its_line(self):
        page_a, page_b = "docs/concepts/a-page.md", "docs/concepts/b-page.md"
        root = self.store_repo({page_a: concept_page(["record: concept-decision"]), page_b: concept_page(["record: second-decision"]),
                                self.RECORD: self.RECORD_TEXT, self.SECOND_RECORD: concept_decision(bullets=(GREEN_BULLET,))},
                               [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
        built = self.head(root)
        self.assertEqual(self.cli(root)[0], 0, "--concepts should write both pages")
        before_b = read(os.path.join(root, *page_b.split("/")))
        edited = self.add_store_commit(root, [], files={self.RECORD: concept_decision(bullets=(MERGE_BULLET, GREEN_BULLET))}, move_store=False)
        later = self.unrelated_commit(root)
        self.assertEqual(self.member_commit(root, self.RECORD), edited, "scope: page a's member must sit at the edit")
        self.assertEqual(self.member_commit(root, self.SECOND_RECORD), built, "scope: page b's member must sit at the first commit")
        self.assertEqual(self.head(root), later, "scope: HEAD must sit past both")
        self.assertEqual(self.cli(root)[0], 0, "--concepts should regenerate both pages")
        self.assertIn("\n" + self.built_records(edited) + "\n", read(os.path.join(root, *page_a.split("/"))),
                      "page a must name the edit of its member (%s), not HEAD (%s)" % (edited, later))
        self.assertEqual(read(os.path.join(root, *page_b.split("/"))), before_b,
                         "a commit that edits only page a's member should leave page b byte-identical")

    def moved_member_check(self, moved):
        """A page built at the first commit, then its member record gone at HEAD: `git rm` when `moved` is None, else
        `git mv` to `moved`. --check must fail, and name the page and the slug, never pass on the old path at the old commit."""
        root, built = self.records_repo()
        self.assertEqual(self.cli(root)[0], 0, "--concepts should write the page at the first commit")
        if moved is None:
            self.git(root, "rm", "-q", self.RECORD)
        else:
            self.git(root, "mv", self.RECORD, moved)
        self.add_store_commit(root, [], move_store=False)
        self.assertEqual(self.git_rc(root, "cat-file", "-e", built + ":" + self.RECORD), 0, "scope: the record must exist at the recorded commit")
        self.assertNotEqual(self.git_rc(root, "cat-file", "-e", "HEAD:" + self.RECORD), 0, "scope: the record must be gone at HEAD")
        code, out = self.cli_text(root, "--check")
        self.assertNotEqual(code, 0, "a member record gone after the recorded commit should fail --check, got %d (output %r)" % (code, out))
        self.assertIn(self.FIXTURE_PAGE, out, "--check should name the page whose member is gone: %r" % out)
        self.assertIn("concept-decision", out, "--check should name the missing member slug: %r" % out)

    def test_concept_check_fails_when_a_member_record_is_deleted_after_the_recorded_commit(self):
        self.moved_member_check(None)

    def test_concept_check_fails_when_a_member_record_is_renamed_after_the_recorded_commit(self):
        self.moved_member_check("docs/decisions/renamed-decision.md")

    def shallow_clone_of(self, root):
        """A `--depth 1` clone of the fixture `root`, with origin/roadmap fetched at its tip, so the store reads and the
        clone's own history is the only shallow part."""
        clone = os.path.join(self.tree({}), "shallow")
        self.git(self.run_dir, "clone", "-q", "--depth", "1", "file://" + root, clone)
        self.git(clone, "fetch", "-q", "--depth", "1", "file://" + root, "refs/remotes/origin/roadmap:refs/remotes/origin/roadmap")
        return clone

    def test_concepts_in_a_shallow_clone_exits_unknown_and_writes_no_page(self):
        """A record's last touch can lie past a shallow clone's boundary, so the write cannot name the records commit: it
        exits unknown with a plain reason and leaves the page alone."""
        root, built = self.records_repo()
        self.unrelated_commit(root)
        clone = self.shallow_clone_of(root)
        path = os.path.join(clone, *self.FIXTURE_PAGE.split("/"))
        before = read(path)
        self.assertEqual(self.git_out(clone, "rev-parse", "--is-shallow-repository"), "true", "scope: the clone must be shallow")
        self.assertEqual(hook_catalog.ruled_store.store_commit(clone), built, "scope: the clone must read the store tip, so the shallow case is what decides")
        boundary = self.git_out(clone, "rev-parse", "HEAD")
        self.assertNotEqual(boundary, built, "scope: the clone's HEAD must sit past the record's last touch")
        self.assertEqual(self.git_out(clone, "log", "-1", "--format=%H", "--", self.RECORD), boundary,
                         "scope: the clone reads its boundary commit as the record's last touch, which is not the true one (%s)" % built)
        code, out, err = generator(clone, "--concepts")
        self.assertEqual(code, self.EXIT_UNKNOWN, "--concepts in a shallow clone should exit unknown (%d), got %d (output %r)"
                         % (self.EXIT_UNKNOWN, code, out + err))
        self.assertIn("shallow", out + err, "the reason should say the clone is shallow: %r" % (out + err))
        self.assertEqual(read(path), before, "--concepts in a shallow clone should write no page")

    def test_concepts_in_a_shallow_clone_writes_a_ruling_only_page(self):
        """A page set that lists no record member reads no record's last touch, so the shallow boundary does not matter:
        --concepts exits 0 and writes the page."""
        root = self.store_repo({self.FIXTURE_PAGE: concept_page(["ruling: r-one"])},
                               [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
        store = self.head(root)
        clone = self.shallow_clone_of(root)
        path = os.path.join(clone, *self.FIXTURE_PAGE.split("/"))
        self.assertEqual(self.git_out(clone, "rev-parse", "--is-shallow-repository"), "true", "scope: the clone must be shallow")
        self.assertEqual(hook_catalog.ruled_store.store_commit(clone), store, "scope: the clone must read the store tip, so the shallow case is what decides")
        code, out = self.cli(clone)
        self.assertEqual(code, 0, "--concepts in a shallow clone should exit 0 for a ruling-only page, got %d (stdout %r)" % (code, out))
        self.assertIn("\n" + self.built_from(store) + "\n", read(path), "--concepts should write the ruling-only page in a shallow clone: %r" % read(path))

    def test_concepts_moves_a_records_line_to_the_edit_a_merge_of_main_brings_in(self):
        """The control: a merge of main that brings a member edit names that edit's commit, not the merge."""
        root, _built = self.records_repo()
        main = self.git_out(root, "symbolic-ref", "--short", "HEAD")
        self.git(root, "switch", "-q", "-c", "feature")
        path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
        self.assertEqual(self.cli(root)[0], 0, "--concepts should write the page on the feature branch")
        self.unrelated_commit(root)  # feature diverges from main, so the merge below is a real merge
        self.git(root, "switch", "-q", main)
        edited = self.add_store_commit(root, [], files={self.RECORD: concept_decision(bullets=(MERGE_BULLET, GREEN_BULLET))}, move_store=False)
        self.git(root, "switch", "-q", "feature")
        self.git(root, "merge", "-q", "--no-ff", "-m", "Merge main into feature", main)
        merged = self.head(root)
        self.assertNotEqual(merged, edited, "scope: HEAD must be the merge, past the edit")
        self.assertEqual(self.member_commit(root, self.RECORD), edited, "scope: the merge must bring the record edit, so its newest touch is the edit")
        code, out = self.cli(root)
        self.assertEqual(code, 0, "--concepts should regenerate the page after the merge, got %d (stdout %r)" % (code, out))
        self.assertIn("\n" + self.built_records(edited) + "\n", read(path),
                      "the page must name the edit the merge brought in (%s), not the merge (%s)" % (edited, merged))

    def test_concepts_exits_nonzero_after_a_committed_member_delete_instead_of_an_unknown_line(self):
        root, built = self.records_repo()
        path = os.path.join(root, *self.FIXTURE_PAGE.split("/"))
        self.assertEqual(self.cli(root)[0], 0, "--concepts should write the page at the first commit")
        self.git(root, "rm", "-q", self.RECORD)
        self.add_store_commit(root, [], move_store=False)
        self.assertEqual(self.git_rc(root, "cat-file", "-e", built + ":" + self.RECORD), 0, "scope: the record must exist at the first commit")
        self.assertNotEqual(self.git_rc(root, "cat-file", "-e", "HEAD:" + self.RECORD), 0, "scope: the record must be gone at HEAD")
        code, out = self.cli_text(root)
        self.assertNotEqual(code, 0, "--concepts after a committed member delete should exit nonzero, got %d (output %r)" % (code, out))
        self.assertIn("%s: member record concept-decision has no file" % self.FIXTURE_PAGE, out,
                      "the message should name the page, then the deleted member's slug: %r" % out)
        self.assertNotIn("- unknown:", read(path), "--concepts should not write an unknown line for a deleted member: %r" % read(path))

    # Read cost (cases B to E). run_check runs run_concepts in this process, so the opens of layout.json and the git
    # starts can be counted. Each fixture is built by --concepts, then checked in this process.
    def run_check(self, root):
        """(exit code, output pieces) of run_concepts(True) on the fixture `root`, in this process."""
        pieces = []
        with mock.patch.object(hook_catalog, "ROOT", root), mock.patch.object(hook_catalog, "emit", side_effect=pieces.append):
            code = hook_catalog.run_concepts(True)
        return code, pieces

    def layout_opens(self, root):
        """(exit code, output pieces, opens): opens counts the opens of the real layout.json made through the layout
        module's `open` during the check. An earlier run's memo is cleared first, when the module has one."""
        getattr(hook_catalog.layout, "_reset", lambda: None)()
        want = os.path.normcase(os.path.realpath(hook_catalog.layout.LAYOUT_PATH))
        real, seen = builtins.open, []

        def opener(file, *args, **kwargs):
            if isinstance(file, (str, os.PathLike)) and os.path.normcase(os.path.realpath(os.fsdecode(file))) == want:
                seen.append(file)
            return real(file, *args, **kwargs)

        with mock.patch.object(hook_catalog.layout, "open", opener, create=True):
            code, pieces = self.run_check(root)
        return code, pieces, len(seen)

    def git_starts(self, root):
        """(exit code, output pieces, starts): starts counts the git starts that ruled_store._git makes during the check."""
        real, starts = hook_catalog.ruled_store._git, []

        def counting(repo_dir, args, text=None):
            starts.append(list(args))
            return real(repo_dir, args, text)

        with mock.patch.object(hook_catalog.ruled_store, "_git", counting):
            code, pieces = self.run_check(root)
        return code, pieces, len(starts)

    def record_bullet(self, slug):
        return "- **%s rule** Owner ruling, 2026-11-20: the text of %s." % (slug, slug)

    def cost_repo(self, pages, members):
        """(root, page paths): a fixture with `pages` concept pages that each list the same `members` records, built by
        --concepts. Each record holds its own ruling, so no two records share a blob."""
        slugs = ["cost-record-%d" % n for n in range(members)]
        files = {"docs/decisions/%s.md" % slug: concept_decision(bullets=(self.record_bullet(slug),)) for slug in slugs}
        rels = ["docs/concepts/cost-page-%d.md" % n for n in range(pages)]
        for rel in rels:
            files[rel] = concept_page(["record: %s" % slug for slug in slugs])
        root = self.store_repo(files, [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
        self.assertEqual(self.cli(root)[0], 0, "scope: --concepts should build %d pages of %d members" % (pages, members))
        return root, rels

    def recorded_commits(self, root, rels):
        """The distinct commits the pages at `rels` record: each page's store commit and its records commit."""
        commits = set()
        for rel in rels:
            text = read(os.path.join(root, *rel.split("/")))
            commits.update(found for found in (hook_catalog.recorded_commit(text), hook_catalog.recorded_records_commit(text)) if found)
        return commits

    def drop_blob(self, root, commit, rel):
        """Remove the loose object of `rel` at `commit`: git still reads the commit, but cannot read that file."""
        blob = self.git_out(root, "rev-parse", "%s:%s" % (commit, rel))
        self.drop_loose(root, blob, "the blob of %s" % rel)
        self.assertNotEqual(self.git_rc(root, "cat-file", "-e", blob), 0, "scope: the blob of %s is still readable" % rel)

    def test_doubling_the_record_members_leaves_the_layout_opens_of_the_check_unchanged(self):
        """Two pages, each listing 2 records, then 4: the check opens layout.json as often in both. A layout read for
        each record lookup would double the opens."""
        small_root, _rels = self.cost_repo(2, 2)
        code, pieces, small = self.layout_opens(small_root)
        self.assertEqual((code, pieces), (0, []), "scope: the 2-member fixture should check clean (exit %d, output %r)" % (code, pieces))
        self.assertGreaterEqual(small, 1, "scope: the counter saw no read of layout.json, so the count proves nothing")
        big_root, _rels = self.cost_repo(2, 4)
        code, pieces, big = self.layout_opens(big_root)
        self.assertEqual((code, pieces), (0, []), "scope: the 4-member fixture should check clean (exit %d, output %r)" % (code, pieces))
        self.assertEqual(big, small, "doubling the record members changed the layout.json opens of the check: %d with 2 members, %d with 4"
                         % (small, big))

    def test_check_git_starts_stay_within_three_per_page_plus_distinct_commits(self):
        """Three pages of two records: the check starts git at most three times for each page, plus once for each
        distinct commit the pages record."""
        root, rels = self.cost_repo(3, 2)
        code, pieces, starts = self.git_starts(root)
        self.assertEqual((code, pieces), (0, []), "scope: the fixture should check clean (exit %d, output %r)" % (code, pieces))
        self.assertGreaterEqual(starts, 1, "scope: the counter saw no git start, so the count proves nothing")
        commits = self.recorded_commits(root, rels)
        bound = 3 * len(rels) + len(commits)
        self.assertLessEqual(starts, bound, "the check started git %d times for %d pages and %d distinct commits, want at most %d"
                             % (starts, len(rels), len(commits), bound))

    def test_doubling_the_record_members_does_not_grow_the_check_git_starts(self):
        small_root, _rels = self.cost_repo(3, 2)
        code, pieces, small = self.git_starts(small_root)
        self.assertEqual((code, pieces), (0, []), "scope: the 2-member fixture should check clean (exit %d, output %r)" % (code, pieces))
        big_root, _rels = self.cost_repo(3, 4)
        code, pieces, big = self.git_starts(big_root)
        self.assertEqual((code, pieces), (0, []), "scope: the 4-member fixture should check clean (exit %d, output %r)" % (code, pieces))
        self.assertLessEqual(big, small, "doubling the record members grew the check's git starts: %d with 2 members, %d with 4" % (small, big))

    def test_pages_with_no_records_stay_within_the_same_bound(self):
        """Three pages with no record member, the empty state: the same bound, with the store commit the one distinct commit."""
        root, rels = self.cost_repo(3, 0)
        code, pieces, starts = self.git_starts(root)
        self.assertEqual((code, pieces), (0, []), "scope: the empty fixture should check clean (exit %d, output %r)" % (code, pieces))
        self.assertGreaterEqual(starts, 1, "scope: the counter saw no git start, so the count proves nothing")
        bound = 3 * len(rels) + len(self.recorded_commits(root, rels))
        self.assertLessEqual(starts, bound, "the check started git %d times for %d empty pages, want at most %d" % (starts, len(rels), bound))

    def test_a_lost_blob_for_one_record_gives_its_page_an_unknown_line_and_exit_3(self):
        """Page one lists records A and B, page two lists A alone. B's blob is lost at the records commit: page one gets
        the unknown line, page two checks clean, and the exit is 3."""
        slugs = ("lost-a", "lost-b")
        files = {"docs/decisions/%s.md" % slug: concept_decision(bullets=(self.record_bullet(slug),)) for slug in slugs}
        files["docs/concepts/lost-one.md"] = concept_page(["record: lost-a", "record: lost-b"])
        files["docs/concepts/lost-two.md"] = concept_page(["record: lost-a"])
        root = self.store_repo(files, [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
        records = self.head(root)
        self.assertEqual(self.cli(root)[0], 0, "scope: --concepts should build both pages")
        self.drop_blob(root, records, "docs/decisions/lost-b.md")
        code, out = self.cli_text(root, "--check")
        self.assertEqual(code, self.EXIT_UNKNOWN, "a lost blob should exit unknown (%d), got %d (output %r)" % (self.EXIT_UNKNOWN, code, out))
        self.assertEqual(out.splitlines(), ["unknown: docs/concepts/lost-one.md records records commit %s, whose files git cannot read here" % records],
                         "only page one should say unknown, once: %r" % out)

    def test_a_record_the_records_commit_does_not_hold_is_not_unreadable(self):
        """A page names a record that no listed folder holds. git reads the records commit fine, so the check does not say
        unknown: it reads the page as the build left it, exit 0."""
        files = {"docs/decisions/absent-a.md": concept_decision(bullets=(self.record_bullet("absent-a"),)),
                 "docs/concepts/absent-page.md": concept_page(["record: absent-a", "record: absent-missing"])}
        root = self.store_repo(files, [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
        self.assertEqual(self.cli(root)[0], 0, "scope: --concepts should build the page with the missing record")
        self.assertIn("has no file in a listed record folder", read(os.path.join(root, "docs", "concepts", "absent-page.md")),
                      "scope: the build should write the missing record's unknown line")
        code, out = self.cli_text(root, "--check")
        self.assertEqual((code, out), (0, ""), "a record the commit does not hold should check clean, got exit %d (output %r)" % (code, out))

    def test_a_broken_page_between_two_stale_pages_keeps_the_output_order_and_exit_1(self):
        """Pages a, b and c: a and c are stale, b has no markers. The output holds a's line, then b's error, then c's line,
        and the exit is 1, as today."""
        rels = ["docs/concepts/order-a.md", "docs/concepts/order-b.md", "docs/concepts/order-c.md"]
        files = {rel: concept_page(["ruling: r-one"]) for rel in rels}
        root = self.store_repo(files, [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
        self.assertEqual(self.cli(root)[0], 0, "scope: --concepts should build the three pages")
        for rel in (rels[0], rels[2]):
            edited = read(os.path.join(root, *rel.split("/"))).replace('"Ruling one."', '"Ruling one, edited by hand."')
            self.assertIn("edited by hand", edited, "scope: the hand edit of %s changed nothing" % rel)
            put(root, rel, edited)
        put(root, rels[1], "# Broken page\n\nNo markers here.\n")
        code, out = self.cli_text(root, "--check")
        want = ["%s is stale: run %s --concepts" % (rels[0], hook_catalog.REGEN),
                "%s: the page needs one %s, then one %s" % (rels[1], CONCEPT_BEGIN, CONCEPT_END),
                "%s is stale: run %s --concepts" % (rels[2], hook_catalog.REGEN)]
        self.assertEqual(out.splitlines(), want, "the output lines or their order changed (exit %d)" % code)
        self.assertEqual(code, 1, "a stale page and a broken page should exit 1, got %d" % code)

    def test_a_git_read_that_failed_once_does_not_mark_the_next_page_unknown(self):
        """Two pages cite one record at one commit. The first record read git makes fails once, so page one prints an
        unknown line for the record. Page two reads the same record at the same commit and git answers, so page two
        prints no unknown line for it: a failed read is not held for the rest of the run."""
        first, second = "docs/concepts/a-first.md", "docs/concepts/b-second.md"
        files = {rel: concept_page(["record: concept-decision"]) for rel in (first, second)}
        files[self.RECORD] = self.RECORD_TEXT
        root = self.store_repo(files, [concept_entry("r-one", AT, "Ruling one.", quote="Ruling one.")])
        self.assertEqual(self.cli(root)[0], 0, "scope: --concepts should build both pages")
        records = {hook_catalog.recorded_records_commit(read(os.path.join(root, *rel.split("/")))) for rel in (first, second)}
        self.assertEqual(len(records), 1, "scope: the two pages should record one records commit, got %r" % records)
        real, failed = hook_catalog.ruled_store._git, []

        def first_record_read_fails(repo_dir, args, text=None):
            # The first cat-file of the run reads the store, so the failure is keyed to the first one that names the record.
            if not failed and list(args) == ["cat-file", "--batch"] and text and self.RECORD.encode() in text:
                failed.append(list(args))
                return 128, b""
            return real(repo_dir, args, text)

        with mock.patch.object(hook_catalog.ruled_store, "_git", first_record_read_fails):
            code, pieces = self.run_check(root)
        self.assertEqual(len(failed), 1, "scope: the injected failure never reached a record read (exit %d, output %r)" % (code, pieces))
        self.assertTrue(any(first in piece and "unknown" in piece for piece in pieces),
                        "scope: page one should read the failed record as unknown (exit %d, output %r)" % (code, pieces))
        held = [piece for piece in pieces if second in piece and "unknown" in piece]
        self.assertEqual(held, [], "page two printed an unknown line for a record git reads at its commit, carried over from "
                         "page one's failed read: %r" % pieces)


# ---- the outsider fixed numbers section: one page section rendered from hooks/limits.json --------------

LIMITS_PY = os.path.join(ROOT, "hooks", "limits.py")
LIMITS_ROWS = [
    {"id": "fixture-read-limit", "value": 4321, "unit": "tokens", "imposer": "Claude Code Read tool",
     "source": 'https://example.invalid/read-tool, "one call returns at most 4,321 tokens"', "date": "2026-11-01",
     "source_kind": "outside-doc"},
    {"id": "fixture-review-rounds", "value": 3, "unit": "rounds", "imposer": "owner", "owner_picked": True,
     "source": "owner, 12:59 CST Dec 2 2026: keep", "date": "2026-12-02", "source_kind": "owner-ruling"},
]
LIMITS_COLUMNS = ["id", "value", "unit", "imposer", "source", "date"]
SECTION_HEAD = re.compile(r"^(#+) Outsider fixed numbers$", re.M)


def table_cells(line):
    return [cell.strip().strip("`").strip() for cell in line.strip().strip("|").split("|")]


def section_of(page, head):
    """The text under the heading that the pattern `head` matches (its first group holds the hashes), up to the next heading of the
    same or a higher level, or None when the page has no such heading."""
    found = head.search(page)
    if not found:
        return None
    rest = page[found.end():]
    nxt = re.search(r"^#{1,%d} " % len(found.group(1)), rest, re.M)
    return rest[:nxt.start()] if nxt else rest


class OutsiderNumbersSection(Tree):
    """docs/catalog.md's "Outsider fixed numbers" section renders from hooks/limits.json: one row per limit, and a
    change to that file makes the page stale until it is regenerated (decision outsider-fixed-numbers)."""

    def limits_root(self, rows):
        tree = clean()
        tree["hooks/limits.json"] = json.dumps({"rows": rows}, indent=1)
        root = self.tree(tree)
        if os.path.isfile(LIMITS_PY):  # the reader, for a generator that imports it from the fixture's hooks folder
            put(root, "hooks/limits.py", read(LIMITS_PY))
        return root

    def section(self, page):
        """The text under the section's heading, up to the next heading of the same or a higher level, or None."""
        return section_of(page, SECTION_HEAD)

    def test_section_has_one_row_per_limit_read_from_the_fixture_file(self):
        root = self.limits_root(LIMITS_ROWS)
        self.publish(root)
        section = self.section(read(os.path.join(root, "docs", "catalog.md")))
        self.assertIsNotNone(section, "docs/catalog.md has no Outsider fixed numbers section")
        self.assertIn("hooks/limits.json", section,
                      "the Outsider fixed numbers section does not name hooks/limits.json as the one home")
        lines = [table_cells(line) for line in section.splitlines() if line.strip().startswith("|")]
        self.assertTrue([cells for cells in lines if [c.lower() for c in cells] == LIMITS_COLUMNS],
                        "the section has no table with the columns id, value, unit, imposer, source, date")
        for row in LIMITS_ROWS:
            found = [cells for cells in lines if cells[:1] == [row["id"]]]
            self.assertTrue(found, "the section has no row for limit %s" % row["id"])
            cells = dict(zip(LIMITS_COLUMNS, found[0]))
            for column in ("value", "unit", "date"):
                self.assertEqual(cells[column], str(row[column]),
                                 "limit %s: its %s cell is %r, not %r" % (row["id"], column, cells[column], str(row[column])))
            for column in ("imposer", "source"):  # an owner-picked row may carry a marker after its imposer
                self.assertTrue(cells[column].startswith(row[column]),
                                "limit %s: its %s cell is %r, which does not start with %r"
                                % (row["id"], column, cells[column], row[column]))

    def test_a_changed_limits_file_makes_the_page_stale_until_regenerated(self):
        root = self.limits_root(LIMITS_ROWS)
        self.publish(root)
        code, out, err = generator(root, "--check")
        self.assertEqual(code, 0, "scope: a page just published does not pass --check: " + out + err)
        changed = [dict(LIMITS_ROWS[0], value=9999), LIMITS_ROWS[1]]
        put(root, "hooks/limits.json", json.dumps({"rows": changed}, indent=1))
        code, out, err = generator(root, "--check")
        self.assertEqual(code, 1, "--check exits %d after hooks/limits.json changed, not 1: the page is not rendered from that file"
                         % code)
        self.assertIn("catalog", out + err, "--check does not name the stale page: %r" % (out + err))


TAG_TITLE = "Tagged size limits"  # the generated section that flags each row of the record's tag table (decision outsider-fixed-numbers)
TAG_HEAD = re.compile(r"^(#+) %s$" % re.escape(TAG_TITLE), re.M)
TAG_COLUMNS = ["file", "constant", "value", "flag"]  # the header of the section's table, compared lowercased
TAG_DECISION = "decisions/outsider-fixed-numbers.md"  # the record that holds the tag table, as a fixture writes it (the real one is in docs/decisions)
TAG_FILE = "hooks/reply_judge.py"
TAG_ROWS = [  # (file, constant, value, what it limits): the two rows the fixture's tag table holds
    (TAG_FILE, "READS_MAX", "3000 characters", "The read list's total size in the reply judge's prompt."),
    (TAG_FILE, "READ_ITEM_MAX", "200 characters", "One read-list entry. A longer entry is cut to this size."),
]
TAG_CODE = "READS_MAX = 3000\nREAD_ITEM_MAX = 200\n"  # the two constants of TAG_ROWS, as the file holds them
REAL_TAGGED = {"READS_MAX", "READ_ITEM_MAX", "AGENT_FILES_BYTES_MAX", "MAIN_TRANSCRIPT_BYTES_MAX"}  # the four rows of the real tag table


def tag_decision(rows):
    """A decision record whose tag table holds `rows`, laid out as the real record is: the ruling, the kind and home lines, then the table."""
    head = ("# Only an outsider's or the owner's number may stop or alter a run\n\n"
            "## The ruling\n\n"
            "owner, 2026-12-13 12:07 CST: \"this for now, i'll reconsider A someday maybe if i end up getting frustrated\"\n\n"
            "Kind: process\nHome: lint/find_time_pinned.py\n\n"
            "## Tag table: uncited self-set size limits\n\n"
            "| File | Constant | Value | What it limits |\n|---|---|---|---|\n")
    return head + "".join("| `%s` | `%s` | %s | %s |\n" % row for row in rows)


def tagged_rows_of(page):
    """The rows of the Tagged size limits table in `page`, as a set of (file, constant, value, flag) tuples, or None when the
    page has no such section or no table with the columns File, Constant, Value and Flag."""
    section = section_of(page, TAG_HEAD)
    if section is None:
        return None
    cells = [table_cells(line) for line in section.splitlines() if line.strip().startswith("|")]
    header = [row for row in cells if [c.lower() for c in row] == TAG_COLUMNS]
    if not header:
        return None
    return {tuple(row) for row in cells if row not in header and not row[0].startswith("---")}


def tagged_expected(rows):
    """The table's rows for a tag table holding `rows`: each file, constant and value, flagged `tagged`."""
    return {(file, constant, value, "tagged") for file, constant, value, _what in rows}


class TaggedSizeLimits(Tree):
    """docs/catalog.md's "Tagged size limits" section flags each row of the record's tag table (decision outsider-fixed-numbers,
    step size-limit-tag-flag) as `tagged`. The table is closed to that tag table: a size limit in code that no row names gets no
    row. A citation on a tagged limit does not remove its row (the owner's 11:27 CST Dec 13 words: a tagged limit stays flagged
    until the owner resolves all of the size limit stuff). The flag is no red build: the page stays current and --check exits 0."""

    def tagged_root(self, rows, code=TAG_CODE):
        tree = clean()
        tree[TAG_DECISION] = tag_decision(rows)
        tree[TAG_FILE] = code
        root = self.tree(tree)
        self.publish(root)
        return root

    def tagged(self, root):
        rows = tagged_rows_of(read(os.path.join(root, "docs", "catalog.md")))
        self.assertIsNotNone(rows, "docs/catalog.md has no section '%s' with the columns File, Constant, Value and Flag" % TAG_TITLE)
        return rows

    def test_the_section_flags_each_row_of_the_tag_table_as_tagged(self):
        root = self.tagged_root(TAG_ROWS)
        self.assertEqual(self.tagged(root), tagged_expected(TAG_ROWS),
                         "the tagged section does not hold one 'tagged' row per row of the record's tag table")

    def test_the_flag_fails_nothing_while_the_page_is_current(self):
        root = self.tagged_root(TAG_ROWS)
        self.tagged(root)
        code, out, err = generator(root, "--check")
        self.assertEqual(code, 0, "--check fails on a current page that carries the tagged section: " + out + err)

    def test_a_size_limit_the_tag_table_does_not_name_gets_no_row(self):
        root = self.tagged_root(TAG_ROWS, code=TAG_CODE + "EXTRA_CHARS = 50\n")
        self.assertEqual(self.tagged(root), tagged_expected(TAG_ROWS),
                         "the tagged section lists a size limit that the tag table does not name (EXTRA_CHARS): the section is not closed")

    def test_a_citation_on_a_tagged_limit_does_not_remove_its_row(self):
        code = ("READS_MAX = 3000  # owner, 2026-12-14 09:30 CST: \"three thousand characters is fine\"\n"
                "READ_ITEM_MAX = 200\n")
        root = self.tagged_root(TAG_ROWS, code=code)
        self.assertEqual(self.tagged(root), tagged_expected(TAG_ROWS),
                         "a citation on READS_MAX changed or removed its tagged row: approving one limit does not remove its row")

    def test_a_changed_tag_table_makes_the_page_stale_until_regenerated(self):
        root = self.tagged_root(TAG_ROWS)
        code, out, err = generator(root, "--check")
        self.assertEqual(code, 0, "scope: a page just published does not pass --check: " + out + err)
        put(root, TAG_DECISION, tag_decision(TAG_ROWS + [(TAG_FILE, "EXTRA_CHARS", "50 characters", "A new row.")]))
        code, out, err = generator(root, "--check")
        self.assertEqual(code, 1, "--check exits %d after the tag table changed, not 1: the tagged section is not rendered from that table"
                         % code)

    def test_the_real_page_flags_the_four_limits_of_the_reply_judge_read_list(self):
        rows = tagged_rows_of(read(real_page(PAGE)))
        self.assertIsNotNone(rows, "the real docs/catalog.md has no section '%s' with the columns File, Constant, Value and Flag" % TAG_TITLE)
        self.assertEqual({row[1] for row in rows}, REAL_TAGGED,
                         "the real tagged section does not name the four limits of the record's tag table")
        self.assertEqual({row[3] for row in rows}, {"tagged"}, "a real tagged row does not carry the flag 'tagged'")


class GeneratedPageSet(unittest.TestCase):
    """The generated pages a page-only commit may carry (decision records-index-at-merge). One constant names the fully generated pages, and
    is_generated_page answers for a path: the concept pages come from is_concept_page. merge.py asks the predicate and keeps no copy of the list."""

    def test_generated_pages_names_the_records_and_catalog_pages_as_one_constant(self):
        pages = getattr(hook_catalog, "GENERATED_PAGES", None)
        self.assertIsNotNone(pages, "lint/hook_catalog.py has no GENERATED_PAGES constant, so the page-only set has no home")
        self.assertEqual(set(pages), {"docs/records.md", "docs/catalog.md"}, "GENERATED_PAGES does not list exactly the records and catalog pages")
        # hooks/guard_merge.py keeps its own literal copy of this list (IGNORED_PAGES), so a page added here must reach the guard too.
        hooks = os.path.join(ROOT, "hooks")
        sys.path.insert(0, hooks)
        try:
            from guard_merge import IGNORED_PAGES
        finally:
            sys.path.remove(hooks)
        self.assertEqual(set(IGNORED_PAGES), set(pages), "hooks/guard_merge.py IGNORED_PAGES is not GENERATED_PAGES: the guard keeps a different page off main")

    def test_is_generated_page_accepts_the_two_pages_and_each_concept_page_and_no_other_path(self):
        predicate = getattr(hook_catalog, "is_generated_page", None)
        self.assertIsNotNone(predicate, "lint/hook_catalog.py has no is_generated_page predicate, so merge.py has no home to ask")
        for rel in ("docs/records.md", "docs/catalog.md", "docs/concepts/merge-pilot.md", "docs\\catalog.md", "docs\\concepts\\merge-pilot.md"):  # the backslash spellings: a Windows path reads the same page
            self.assertTrue(predicate(rel), "is_generated_page refuses %s, which the generator writes" % rel)
        for rel in ("docs/concepts/README.md", "docs/concepts/sub/merge-pilot.md", "docs/decisions/merge-pilot.md", "docs/notes.md",
                    "docs/catalog.md.bak", "notes.txt"):
            self.assertFalse(predicate(rel), "is_generated_page accepts %s, which the generator does not write" % rel)


class OutFolder(Tree):
    def test_g1_out_writes_the_pages_under_the_folder_and_changes_no_tracked_file(self):
        # The tracked records page is stale and the tree is clean. --out writes the fresh pages to its folder and touches
        # no tracked file.
        root = self.tree(with_records())
        self.publish(root)
        fixture_git(root, "init", "-q")
        fixture_git(root, "add", "-A")
        fixture_git(root, "commit", "-q", "--no-verify", "-m", "pages")
        put(root, "debts/new-gap.md", DEBT.replace("Gap one", "New gap"))
        fixture_git(root, "add", "-A")
        fixture_git(root, "commit", "-q", "--no-verify", "-m", "debt, page not regenerated")
        self.assertEqual(fixture_git(root, "status", "--porcelain"), "", "scope: the fixture tree must start clean")
        folder = self.tree({})
        code, out, err = generator(root, "--out", folder)
        self.assertEqual(code, 0, "--out exit %d:\n%s%s" % (code, out, err))
        for rel in ("docs/records.md", "docs/catalog.md"):
            self.assertTrue(os.path.isfile(os.path.join(folder, *rel.split("/"))), "%s was not written under the --out folder" % rel)
        self.assertIn("new-gap", read(os.path.join(folder, "docs", "records.md")))
        self.assertEqual(fixture_git(root, "status", "--porcelain"), "", "--out changed a tracked file")

    def stale_git_tree(self):
        """A committed tree, clean, whose committed records page is stale: a debt was committed and the page was not written."""
        root = self.tree(with_records())
        self.publish(root)
        fixture_git(root, "init", "-q")
        fixture_git(root, "add", "-A")
        fixture_git(root, "commit", "-q", "--no-verify", "-m", "pages")
        put(root, "debts/new-gap.md", DEBT.replace("Gap one", "New gap"))
        fixture_git(root, "add", "-A")
        fixture_git(root, "commit", "-q", "--no-verify", "-m", "debt, page not regenerated")
        self.assertEqual(fixture_git(root, "status", "--porcelain"), "", "scope: the fixture tree must start clean")
        return root

    def assert_out_refused(self, name, root, arg):
        """--out `arg` exits 2 with --out named, and changes no file in the tree."""
        records = os.path.join(root, "docs", "records.md")
        before = read(records)
        code, out, err = generator(root, "--out", arg)
        self.assertEqual(code, 2, "--out %s was not refused (exit %d):\n%s%s" % (name, code, out, err))
        self.assertIn("--out", out + err, name)
        self.assertEqual(read(records), before, "--out %s changed the tracked records page" % name)
        self.assertEqual(fixture_git(root, "status", "--porcelain"), "", "--out %s changed the tree" % name)

    def test_g2_out_refuses_a_folder_inside_the_root_and_writes_nothing(self):
        # --out writes the pages under a folder outside the repo. A folder inside the root is refused, by any path that
        # resolves there, before anything is written. Each leg runs on its own tree, since a run that is not refused writes.
        legs = (
            ("dot", lambda root: "."),
            ("an empty string", lambda root: ""),
            ("a folder in the tree", lambda root: "docs"),
            ("a folder the tree does not have yet", lambda root: os.path.join(root, "made-by-out")),
            ("up and back down", lambda root: os.path.join("docs", "..")),
            ("the root, absolute", lambda root: root),
            ("the root's realpath", lambda root: os.path.realpath(root)),
            ("a folder's realpath", lambda root: os.path.realpath(os.path.join(root, "docs"))),
        )
        for name, arg in legs:
            with self.subTest(name):
                root = self.stale_git_tree()
                self.assert_out_refused(name, root, arg(root))
        with self.subTest("a symlink into the tree"):
            root = self.stale_git_tree()
            link_home = tempfile.mkdtemp(prefix="out_link_", dir=RUN_DIR)
            self.addCleanup(shutil.rmtree, link_home, True)
            link = os.path.join(link_home, "into-docs")
            try:
                os.symlink(os.path.join(root, "docs"), link, target_is_directory=True)
            except (OSError, NotImplementedError) as err:
                self.skipTest("this machine cannot make a symlink, so the symlink leg is not run: %s" % err)
            self.assert_out_refused("a symlink into the tree", root, link)

    def test_g3_link_base_makes_each_row_link_absolute_with_or_without_a_trailing_slash(self):
        # --link-base URL: each row of the records page links to URL and the record's path from the root. A slash is added when URL has none.
        for link in ("https://host.example/o/r/blob/main", "https://host.example/o/r/blob/main/"):
            with self.subTest(link):
                root, folder = self.tree(with_records()), self.tree({})
                code, out, err = generator(root, "--out", folder, "--link-base", link)
                self.assertEqual(code, 0, "--link-base %s exit %d:\n%s%s" % (link, code, out, err))
                page = read(os.path.join(folder, "docs", "records.md"))
                self.assertIn("[`decisions/ruled.md`](https://host.example/o/r/blob/main/decisions/ruled.md)", page,
                              "the row link is not absolute to the base for %s" % link)
                self.assertNotIn("](../decisions/ruled.md)", page, "a relative row link is left on the page for %s" % link)

    def test_g4_out_alone_keeps_relative_row_links_and_names_no_commit(self):
        # The control for g3 and g5: with neither flag, the row links stay relative to docs/ and no line names a commit.
        root, folder = self.tree(with_records()), self.tree({})
        code, out, err = generator(root, "--out", folder)
        self.assertEqual(code, 0, "--out exit %d:\n%s%s" % (code, out, err))
        page = read(os.path.join(folder, "docs", "records.md"))
        self.assertIn("](../decisions/ruled.md)", page, "without --link-base the row link is not the relative path")
        self.assertNotIn("Built from commit", page, "without --built-from the page names a commit")

    def test_g5_built_from_puts_the_commit_on_the_line_under_the_title_of_each_page(self):
        sha = "0123456789abcdef0123456789abcdef01234567"
        root, folder = self.tree(with_records()), self.tree({})
        code, out, err = generator(root, "--out", folder, "--link-base", "https://host.example/o/r/blob/main", "--built-from", sha)
        self.assertEqual(code, 0, "--built-from exit %d:\n%s%s" % (code, out, err))
        for rel in ("docs/records.md", "docs/catalog.md"):
            with self.subTest(rel):
                page = read(os.path.join(folder, *rel.split("/")))
                lines = page.splitlines()
                self.assertEqual(lines[2:3], ["Built from commit %s" % sha], "%s does not name its commit under the title: %r" % (rel, lines[:4]))
                self.assertEqual(page.count("Built from commit"), 1, "%s names a commit more than once" % rel)

    def test_g6_built_from_refuses_anything_but_a_full_commit_id_and_writes_no_page(self):
        bad = ("0123456", "0123456789abcdef0123456789abcdef0123456", "0123456789abcdef0123456789abcdef012345678",
               "0123456789ABCDEF0123456789ABCDEF01234567")
        for sha in bad:
            with self.subTest(sha):
                root, folder = self.tree(with_records()), self.tree({})
                code, out, err = generator(root, "--out", folder, "--built-from", sha)
                self.assertEqual(code, 2, "--built-from %s exit %d, not 2:\n%s%s" % (sha, code, out, err))
                self.assertIn("--built-from", out + err, "the refusal does not name --built-from:\n%s%s" % (out, err))
                self.assertFalse(os.path.exists(os.path.join(folder, "docs", "records.md")), "--built-from %s wrote a page" % sha)

    def test_g7_link_base_or_built_from_without_out_is_refused_and_writes_no_page_into_the_root(self):
        for flags in (("--link-base", "https://host.example/o/r/blob/main"), ("--built-from", "0123456789abcdef0123456789abcdef01234567")):
            with self.subTest(flags[0]):
                root = self.tree(with_records())
                code, out, err = generator(root, *flags)
                self.assertEqual(code, 2, "%s without --out exits %d, not 2:\n%s%s" % (flags[0], code, out, err))
                self.assertIn("--out", out + err, "the refusal does not name --out:\n%s%s" % (out, err))
                self.assertFalse(os.path.exists(os.path.join(root, "docs", "records.md")), "%s without --out wrote a page into the root" % flags[0])


if __name__ == "__main__":
    unittest.main()
