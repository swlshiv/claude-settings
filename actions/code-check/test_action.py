"""Tests the code-check runner on throwaway repos. `python3 actions/code-check/test_action.py`.
Asserts: a tracked language with no row is red (by extension and by shebang), a planted mypy error in
a listed module is red, a shrunk mypy list is red against the base ref, a missing listed module is red,
a listed module renamed off the list is red, a shrink against --main (current main) is red,
Swift, .entitlements and zsh files have rows and zsh skips ShellCheck, an Xcode .xcconfig file needs no row, web app data and image files have rows, archive, sheet, model and node config files have rows, an excluded folder is not scanned, an .astro type error is red and a clean Astro project green, and the
standard's table is whole (every layer runs or has a one-line reason). The comment check reads only added
lines; with no base it is skipped with a reason, and with a base outside the clone it is unknown: red with env CI
set (class UnknownIsRedInCI, decision ci-unknown-is-red), and a printed line with exit 0 without it. The runs
take no CI or GITHUB_EVENT_NAME from the caller: a case that needs one passes it.
Every package.json and package-lock.json in the repo states the typescript version lint/code_check_standard.json pins, exactly, and no overrides or resolutions entry names typescript at another version.
A .mjs file's broken or extensionless relative import, and TS-only syntax in it, is red; its builtin, bare, JSON, .cjs and type-error imports, a JSDoc type, and npm notice lines on stderr are not; a .jsx file's broken import is red, and its markup, extensionless and JSON imports are not; a .js or .cjs file is not checked, and a clean .mjs with no tsc on PATH is red. The tsc command that names many tracked .mjs files stays under CMD_LIMIT, the cmd.exe line length, so the file list cannot fail on Windows.
The tools run from PATH (CODE_CHECK_TOOLS=path), so ruff, mypy, shellcheck (the --pins specs, via pipx) and
astro-check (the tools/ lockfile, via npm ci, bin on PATH) must be installed. Without astro-check the Astro tests
skip and say so, except under CI, where they fail.
The P7 scope-before-subject cases (class ScopeBeforeSubjectCheck) run the check behind the .code-check.json key
scope_before_subject, which is off by default; each case first asserts the Code check reached the JS file."""
import functools, importlib.util, json, os, pathlib, shlex, shutil, subprocess, sys, tempfile, unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "lint"))
import _test_blobless  # noqa: E402  the one home of a `filter: blob:none` clone
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
import _test_standin  # noqa: E402  the one home of a stand-in program, with its .cmd twin on Windows (lint/_test_standin.py)
RUN_FOLDER = _test_temp.run_folder()
RUNNER = os.path.join(HERE, "code_check.py")
# Loaded from its file: the runner's top level only builds constants, and its main runs under __main__ alone.
# No bytecode: a __pycache__ .pyc left in the checkout is copied into lint/test_ci_job.py LintTools' fixture repo, where
# the code check fails it as a file with no language row.
_runner_spec = importlib.util.spec_from_file_location("code_check", RUNNER)
code_check = importlib.util.module_from_spec(_runner_spec)
_dont_write = sys.dont_write_bytecode
sys.dont_write_bytecode = True
try:
    _runner_spec.loader.exec_module(code_check)
finally:
    sys.dont_write_bytecode = _dont_write
STANDARD = os.path.join(HERE, "..", "..", "lint", "code_check_standard.json")
GOOD_PY = "def add(a: int, b: int) -> int:\n    return a + b\n"
BAD_PY = "def add(a: int, b: int) -> int:\n    return str(a)\n"
GOOD_ASTRO = "---\ninterface Props { title: string }\nconst { title } = Astro.props;\nconst n: number = 2;\n---\n<h2>{title} {n}</h2>\n"
BAD_ASTRO = "---\nconst n: number = \"x\";\n---\n<p>{n}</p>\n"
ASTRO_CONFIG = "export default {};\n"
# CI must not go green by skipping: there a missing astro-check fails the test instead.
NEEDS_ASTRO = unittest.skipUnless(shutil.which("astro-check") or os.environ.get("CI"),
                                  "astro-check not on PATH; npm ci in actions/code-check/tools (CI does)")
NEEDS_TSC = unittest.skipUnless(shutil.which("tsc") or os.environ.get("CI"),
                                "tsc not on PATH; npm ci --ignore-scripts --prefix actions/code-check/tools (CI does)")
# cmd.exe runs a .cmd shim (npx.cmd on Windows) only up to 8191 characters. A tsc line that names every tracked .mjs file
# fails past it with "The command line is too long." and no file name in its output.
CMD_LIMIT = 8191
with open(STANDARD, encoding="utf-8") as f:
    TS_PIN = json.load(f)["tools"]["typescript"]
REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
# Where a package file may state typescript. The walk skips node_modules and other checkouts' files (.claude);
# .github stays in, since .github/shoot is tracked.
PIN_KEYS = ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies")
# npm overrides and resolutions force a version with no dependency entry, so the case reads them too.
OVERRIDE_KEYS = ("overrides", "resolutions")
PIN_SKIP = ("node_modules", ".git", ".claude")


def pin_files(root):
    """The package.json and package-lock.json files under root, relative to it. Walks the tree, not git: bin/red-run's copy has no .git."""
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in PIN_SKIP]
        found += [os.path.relpath(os.path.join(dirpath, n), root) for n in filenames if n in ("package.json", "package-lock.json")]
    return sorted(found)


def stated_typescript(path):
    """The typescript versions one package file states: the declared ranges, and for a lock the root's installed copy."""
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    if os.path.basename(path) == "package-lock.json":
        packages = doc.get("packages", {})
        top = packages.get("", {})
        stated = [top[k]["typescript"] for k in PIN_KEYS if "typescript" in top.get(k, {})]
        if "node_modules/typescript" in packages:
            stated.append(packages["node_modules/typescript"]["version"])
        return stated
    return [doc[k]["typescript"] for k in PIN_KEYS if "typescript" in doc.get(k, {})]


def overridden_typescript(path):
    """Each typescript key under a package file's overrides or resolutions, at any depth, as (dotted key path, value). A nested object can name typescript too."""
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    found = []

    def walk(node, where):
        if not isinstance(node, dict):
            return
        for key, value in node.items():
            if key == "typescript":
                found.append((".".join(where + [key]), value))
            walk(value, where + [key])

    for section in OVERRIDE_KEYS:
        walk(doc.get(section, {}), [section])
    return found


def git(cwd, *a):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def put(root, files):
    for name, content in files.items():
        path = os.path.join(root, name)
        if content is None:
            os.remove(path)
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if isinstance(content, bytes):
            with open(path, "wb") as f:
                f.write(content)
            continue
        with open(path, "w", newline="\n") as f:
            f.write(content)


def config(modules, exclude=(), **extra):
    return json.dumps({"exclude": list(exclude), "mypy_modules": list(modules), **extra})


def head(d):
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=d, capture_output=True, text=True).stdout.strip()


def check(files, base_files=None, base=None, main_files=None, main=None, send_base=True, path_tools=True, unset=(), extra=(), repo=True, blobless=False, reachable=True, fetched=(), shallow=False, orphan=False, **env):
    """Commit base_files (when given) as the base, then files on top (None deletes); run the runner.
    main_files (when given) are a commit on top of the base that the PR does not hold, passed as --main;
    the PR's files then go on the base. `base` and `main` name a ref outright; send_base=False omits --base.
    extra is more argv for the runner, such as a flag. unset names are dropped from the run env; env adds or
    replaces variables there. repo=False makes the root no repo at all (no init, no head commit),
    so git ls-files fails there. Pass no base_files or main_files with it: their git add raises there.
    blobless=True runs on a `filter: blob:none` clone of the repo, checked out at the head. The clone first fetches main's copy (the base's, with no main_files) of
    each path of `fetched`; reachable=False then cuts its origin, so no other old file can be read. shallow=True runs on a
    `--depth 1` clone, which holds the head commit alone. orphan=True puts main's commit on a history of its own, or with no
    main_files the head's, so it shares no merge-base. The run env takes CI and GITHUB_EVENT_NAME from env alone, never
    from the caller. Returns (exit, output)."""
    with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
        if repo:
            git(d, "init", "-q", "-b", "main")
        if base_files is not None:
            put(d, base_files)
            git(d, "add", "-A"); git(d, "commit", "-qm", "base")
            base = head(d)
        if main_files is not None:
            if orphan:
                git(d, "checkout", "-q", "--orphan", "unrelated")
            put(d, main_files)
            git(d, "add", "-A"); git(d, "commit", "-qm", "main moved on")
            main = head(d)
            git(d, "checkout", "-q", base)
        if orphan and main_files is None:
            git(d, "checkout", "-q", "--orphan", "unrelated")
        put(d, files)
        if repo:
            git(d, "add", "-A"); git(d, "commit", "-qm", "head", "--allow-empty")
        root = d
        if blobless:
            root = d + "-clone"
            _test_blobless.blobless_clone(d, root)
            for path in fetched:
                git(root, "cat-file", "blob", "%s:%s" % (main or base, path))
            if not reachable:
                _test_blobless.cut_origin(root)
        if shallow:
            root = d + "-shallow"
            git(RUN_FOLDER, "clone", "-q", "--depth", "1", pathlib.Path(d).as_uri(), root)
        args = [sys.executable, RUNNER, "--root", root] + (["--base", base] if base and send_base else []) + (["--main", main] if main else []) + list(extra)
        run_env = {k: v for k, v in os.environ.items() if k not in ("CI", "GITHUB_EVENT_NAME")}
        run_env.update(env)
        for name in unset:
            run_env.pop(name, None)
        run_env.pop("CODE_CHECK_TOOLS", None)
        if path_tools:
            run_env["CODE_CHECK_TOOLS"] = "path"
        p = subprocess.run(args, capture_output=True, text=True, env=run_env)
        return p.returncode, p.stdout + p.stderr


# The dark list-lines switch (--list-lines, off by default; decision source-prose-lint-ships-dark). The judgment's own cases
# are in lint/test_check_list_lines.py; these two prove the Code check runs it only when the switch is on.
LIST_LINES_ARM = ["item%02d" % n for n in range(1, 20)]
LIST_LINES_BASE = '#!/bin/sh\ncase "$1" in\n  %s) echo hit ;;\n  *) echo miss ;;\nesac\n' % "|".join(LIST_LINES_ARM)
LIST_LINES_HEAD = '#!/bin/sh\ncase "$1" in\n  %s) echo hit ;;\n  *) echo miss ;;\nesac\n' % "|".join(LIST_LINES_ARM + ["item20"])
LIST_LINES_LINE = ("scripts/arm.sh:3: list-lines: 20 items on one line, and this change adds one. Rule: claude-settings "
                   "decision lists-one-line-per-item. Fix: python3 ~/.claude/lint/check_list_lines.py --fix scripts/arm.sh")


class CodeCheck(unittest.TestCase):
    def test_clean_repo_is_green(self):
        rc, out = check({".code-check.json": config(["a.py"]), "a.py": GOOD_PY, "README.md": "# t\n"})
        self.assertEqual(rc, 0, out)

    def test_language_with_no_row_is_red(self):
        rc, out = check({".code-check.json": config([]), "main.rs": "fn main() {}\n", "infra/main.tf": "locals {}\n"})
        self.assertNotEqual(rc, 0, out)
        for name in ("main.rs", "infra/main.tf"):
            with self.subTest(file=name):
                self.assertTrue(one_line_with(out, name, "no row"), "%s does not read as a gap:\n%s" % (name, out))

    def test_web_app_data_and_image_files_have_rows(self):
        # A web app repo's own non-code files: env template, worktree list, web manifest, CSV fixture, images.
        rc, out = check({".code-check.json": config([]), ".env.example": "KEY=\n", ".worktreeinclude": ".env\n",
                         "app/public/manifest.webmanifest": "{}\n", "tests/fixtures/rows.csv": "a,b\n1,2\n",
                         "img/a.jpg": "x", "img/b.jpeg": "x", "img/c.webp": "x", "img/d.png": "x"})
        self.assertEqual(rc, 0, out)
        self.assertNotIn("no row", out)

    def test_archive_sheet_model_and_node_config_files_have_rows(self):
        # A data app repo's binary and dotfile kinds; .nvmrc and .npmrc match by whole name, as .gitignore does.
        # .gitkeep and .keep are a whole dotfile name or an extension, and both forms have a row.
        files = {"data/a.csv.gz": "x", "reports/r.xlsx": "x", "models/m.onnx": "x", "data/w.npz": "x", ".nvmrc": "20\n",
                 ".npmrc": "save-exact=true\n", "App/Info.plist": "<plist/>\n", "logs/.gitkeep": "", "tmp/.keep": "",
                 "tmp/dir.keep": "", "data/rows.tsv": "a\tb\n", "rules/names.regex": "^a$\n",
                 "App/Package.resolved": "{}\n", "deploy/app.service": "[Unit]\n"}
        rc, out = check({".code-check.json": config([]), **files})
        for name in files:
            with self.subTest(file=name):
                self.assertFalse(one_line_with(out, name, "no row"), "%s reads as a gap:\n%s" % (name, out))
        self.assertEqual(rc, 0, out)

    def test_jinja_template_reads_as_skipped_with_its_reason(self):
        rc, out = check({".code-check.json": config([]), "deploy/a.conf.j2": "{% if a %}b{% endif %}\n"})
        for layer in ("typecheck", "lint", "format"):
            with self.subTest(layer=layer):
                self.assertIn("jinja %s: skipped, no template linter adopted" % layer, out)
        self.assertEqual(rc, 0, out)

    def test_excel_macro_files_have_rows_and_skip_to_excel_checks(self):
        files = {"vba/Module1.bas": "Option Explicit\n", "vba/Sheet.cls": "Option Explicit\n",
                 "vba/Form.frm": "Option Explicit\n", "vba/Form.frx": "x", "vba/OLD.BAS": "Option Explicit\n"}
        rc, out = check({".code-check.json": config([]), **files})
        self.assertNotIn("no row", out, out)
        for layer in ("typecheck", "lint", "format"):
            with self.subTest(layer=layer):
                self.assertTrue(one_line_with(out, "vba %s: skipped" % layer, "actions/excel-checks"), out)
        self.assertEqual(rc, 0, out)

    def test_unknown_shebang_with_no_row_is_red(self):
        rc, out = check({".code-check.json": config([]), "bin/tool": "#!/usr/bin/env ruby\nputs 1\n"})
        self.assertNotEqual(rc, 0, out)
        self.assertIn("bin/tool", out)

    def test_extensionless_shell_script_gets_shellcheck(self):
        rc, out = check({".code-check.json": config([]), "bin/tool": "#!/bin/sh\ncd /x\nrm -rf $y/z\n"})
        self.assertNotEqual(rc, 0, out)
        self.assertIn("shellcheck", out)

    def test_apple_app_files_have_rows_and_zsh_skips_shellcheck(self):
        # An Apple app repo's own files: Swift, an entitlements plist, zsh scripts by shebang and by extension.
        zsh = "#!/bin/zsh\nparts=(${(s:,:)1})\nprint -P \"%F{green}${#parts}%f\"\n"
        rc, out = check({".code-check.json": config([]), "App/App.swift": "import SwiftUI\n",
                         "App/App.entitlements": "<?xml version=\"1.0\"?>\n<plist version=\"1.0\"><dict/></plist>\n",
                         "bin/build": zsh, "scripts/env.zsh": zsh})
        self.assertEqual(rc, 0, out)
        self.assertNotIn("no row", out)
        self.assertIn("swift lint: skipped", out)
        self.assertIn("zsh lint: skipped", out)
        self.assertNotIn("shellcheck", out)

    def test_xcconfig_build_settings_need_no_row(self):
        # An Xcode build-settings file is key = value text the code check does not lint, so it needs no language row.
        rc, out = check({".code-check.json": config([]), "App/Base.xcconfig": "SWIFT_VERSION = 5.0\n"})
        self.assertNotIn("no row", out, out)
        self.assertEqual(rc, 0, out)

    def test_excluded_folder_is_not_scanned(self):
        rc, out = check({".code-check.json": config([], ["vendor/"]), "vendor/x.rs": "fn main() {}\n"})
        self.assertEqual(rc, 0, out)

    def test_mypy_error_in_listed_module_is_red(self):
        rc, out = check({".code-check.json": config(["a.py"]), "a.py": BAD_PY})
        self.assertNotEqual(rc, 0, out)
        self.assertIn("mypy", out)

    def test_mypy_error_in_unlisted_module_is_not_checked(self):
        rc, out = check({".code-check.json": config(["a.py"]), "a.py": GOOD_PY, "b.py": BAD_PY})
        self.assertEqual(rc, 0, out)

    def test_listed_module_that_is_gone_is_red(self):
        rc, out = check({".code-check.json": config(["a.py", "gone.py"]), "a.py": GOOD_PY})
        self.assertNotEqual(rc, 0, out)
        self.assertIn("gone.py", out)

    def test_shrunk_list_is_red(self):
        base = {".code-check.json": config(["a.py", "b.py"]), "a.py": GOOD_PY, "b.py": GOOD_PY}
        rc, out = check({".code-check.json": config(["a.py"])}, base_files=base)
        self.assertNotEqual(rc, 0, out)
        self.assertIn("b.py", out)
        self.assertIn("shrank", out)

    def test_shrunk_list_whose_base_file_cannot_be_fetched_is_red(self):
        base = {".code-check.json": config(["a.py", "b.py"]), "a.py": GOOD_PY, "b.py": GOOD_PY}
        shrunk = {".code-check.json": config(["a.py"])}
        rc, out = check(shrunk, base_files=base, blobless=True)
        self.assertIn("shrank", out, "the control, a blobless clone whose origin answers, did not judge the list:\n" + out)
        rc, out = check(shrunk, base_files=base, blobless=True, reachable=False)
        self.assertNotEqual(rc, 0, "the base's list could not be read, and the check passed as if the base had none:\n" + out)
        self.assertIn("unknown", out)
        # The merge-base's copy alone cannot be read: main's was fetched before the origin was cut.
        moved = {".code-check.json": config(["a.py", "b.py"], note="main moved")}
        rc, out = check(shrunk, base_files=base, main_files=moved, send_base=False, blobless=True, reachable=False,
                        fetched=(".code-check.json",))
        self.assertNotEqual(rc, 0, "the merge-base's list could not be read, and the shrink against main passed:\n" + out)
        self.assertIn("unknown", out)
        # A base that lacks the file is a first adoption, not a failed read, even with no origin.
        rc, out = check({".code-check.json": config(["a.py"])}, base_files={"a.py": GOOD_PY}, blobless=True, reachable=False)
        self.assertEqual(rc, 0, "a base with no list file is a first adoption:\n" + out)
        # Both lists read, but rename detection cannot fetch the old module: no answer is not "no renames".
        only_base = GOOD_PY + "y: int = 2\n"  # its own blob: the head's checkout holds none of it
        base = {**base, "b.py": only_base}
        renamed = {".code-check.json": config(["a.py"]), "b.py": None, "c.py": only_base + "x: int = 1\n"}
        rc, out = check(renamed, base_files=base, blobless=True, fetched=(".code-check.json",))
        self.assertIn("renamed to c.py", out, "the control, a blobless clone whose origin answers, did not see the rename:\n" + out)
        rc, out = check(renamed, base_files=base, blobless=True, reachable=False, fetched=(".code-check.json",))
        self.assertNotEqual(rc, 0, "renames could not be read, and the check passed as if there were none:\n" + out)
        self.assertIn("renames since", out)

    def test_grown_list_is_green(self):
        base = {".code-check.json": config(["a.py"]), "a.py": GOOD_PY}
        rc, out = check({".code-check.json": config(["a.py", "b.py"]), "b.py": GOOD_PY}, base_files=base)
        self.assertEqual(rc, 0, out)

    def test_added_exclude_item_is_red(self):
        base = {".code-check.json": config([], ["vendor/"]), "vendor/x.rs": "x\n"}
        rc, out = check({".code-check.json": config([], ["vendor/", "src/"]), "src/y.rs": "x\n"}, base_files=base)
        self.assertNotEqual(rc, 0, out)
        self.assertIn("exclude grew", out)
        self.assertIn("src/", out)

    def test_removed_exclude_item_is_green(self):
        base = {".code-check.json": config([], ["vendor/", "old/"])}
        rc, out = check({".code-check.json": config([], ["vendor/"])}, base_files=base)
        self.assertEqual(rc, 0, out)

    def test_empty_or_slash_exclude_item_is_red(self):
        for item in ("", "/", " "):
            rc, out = check({".code-check.json": config([], [item]), "main.rs": "x\n"})
            self.assertNotEqual(rc, 0, repr(item) + out)
            self.assertIn("empty exclude", out)

    def test_deleted_module_may_leave_the_list(self):
        base = {".code-check.json": config(["a.py", "b.py"]), "a.py": GOOD_PY, "b.py": GOOD_PY}
        rc, out = check({".code-check.json": config(["a.py"]), "b.py": None}, base_files=base)
        self.assertEqual(rc, 0, out)

    def test_renamed_module_dropped_from_list_is_red(self):
        base = {".code-check.json": config(["a.py"]), "a.py": GOOD_PY}
        rc, out = check({".code-check.json": config([]), "a.py": None, "b.py": GOOD_PY}, base_files=base)
        self.assertNotEqual(rc, 0, out)
        self.assertIn("mypy list lost a.py, renamed to b.py; list b.py in .code-check.json", out)

    def test_renamed_module_listed_at_new_path_is_green(self):
        base = {".code-check.json": config(["a.py"]), "a.py": GOOD_PY}
        rc, out = check({".code-check.json": config(["b.py"]), "a.py": None, "b.py": GOOD_PY}, base_files=base)
        self.assertEqual(rc, 0, out)

    def test_branch_behind_main_is_green(self):
        # main listed b.py after the fork; the branch never touched the list, so a merge keeps main's item.
        base = {".code-check.json": config(["a.py"]), "a.py": GOOD_PY, "b.py": GOOD_PY}
        rc, out = check({"c.py": GOOD_PY}, base_files=base, main_files={".code-check.json": config(["a.py", "b.py"])})
        self.assertEqual(rc, 0, out)

    def test_shrink_against_main_and_fork_point_is_red(self):
        # No usable --base: main and the merge-base both list b.py, and the branch drops it.
        base = {".code-check.json": config(["a.py", "b.py"]), "a.py": GOOD_PY, "b.py": GOOD_PY}
        rc, out = check({".code-check.json": config(["a.py"])}, base_files=base, main_files={"c.py": GOOD_PY},
                        send_base=False)
        self.assertNotEqual(rc, 0, out)
        self.assertIn("shrank: b.py", out)

    def test_module_renamed_into_excluded_folder_says_move_it_back(self):
        base = {".code-check.json": config(["a.py"], ["vendor/"]), "a.py": GOOD_PY}
        rc, out = check({".code-check.json": config([], ["vendor/"]), "a.py": None, "vendor/a.py": GOOD_PY},
                        base_files=base)
        self.assertNotEqual(rc, 0, out)
        self.assertIn("mypy list lost a.py, renamed to vendor/a.py", out)
        self.assertIn("move it back", out)
        self.assertNotIn("list vendor/a.py", out)

    def test_module_renamed_to_non_python_path_says_move_it_back(self):
        base = {".code-check.json": config(["a.py"]), "a.py": GOOD_PY}
        rc, out = check({".code-check.json": config([]), "a.py": None, "a.txt": GOOD_PY}, base_files=base)
        self.assertNotEqual(rc, 0, out)
        self.assertIn("renamed to a.txt", out)
        self.assertIn("move it back", out)

    def test_same_failure_from_base_and_main_prints_once(self):
        base = {".code-check.json": config(["a.py", "b.py"]), "a.py": GOOD_PY, "b.py": GOOD_PY}
        rc, out = check({".code-check.json": config(["a.py"])}, base_files=base, main_files={"c.py": GOOD_PY})
        self.assertNotEqual(rc, 0, out)
        self.assertEqual(len([l for l in out.splitlines() if "shrank" in l and not l.startswith("::")]), 1, out)

    def test_main_not_in_clone_is_unknown_not_red(self):
        base = {".code-check.json": config(["a.py"]), "a.py": GOOD_PY}
        rc, out = check({"c.py": GOOD_PY}, base_files=base, main="1" * 40)
        self.assertEqual(rc, 0, out)
        self.assertIn("unknown: main", out)

    def test_gone_module_still_listed_gets_one_message(self):
        rc, out = check({".code-check.json": config(["a.py", "gone.py"]), "a.py": GOOD_PY})
        self.assertNotEqual(rc, 0, out)
        self.assertIn("remove it from mypy_modules, or list its new path", out)
        self.assertEqual(len([l for l in out.splitlines() if "gone.py" in l and not l.startswith("::")]), 1, out)

    def test_base_not_in_clone_is_unknown_not_red(self):
        rc, out = check({".code-check.json": config(["a.py"]), "a.py": GOOD_PY}, base="1" * 40)
        self.assertEqual(rc, 0, out)
        self.assertIn("unknown", out)

    def test_list_lines_switch_off_runs_no_judgment(self):
        """Control: with --list-lines left off (the default), the Code check judges no list, so a shell arm that the
        change crowds gets no list-lines line. Scope first: the shell layer ran and passed the file."""
        rc, out = check({"scripts/arm.sh": LIST_LINES_HEAD},
                        base_files={".code-check.json": config([]), "scripts/arm.sh": LIST_LINES_BASE})
        self.assertIn("code-check: shell lint: shellcheck pass", out, "the Code check did not reach the shell file: " + out)
        self.assertNotIn("list-lines", out, "the switch-off run judged a list: " + out)

    def test_list_lines_switch_on_refuses_crowded_shell_arm(self):
        """With --list-lines, the Code check prints the list-lines failure line for a shell arm the change crowds."""
        rc, out = check({"scripts/arm.sh": LIST_LINES_HEAD},
                        base_files={".code-check.json": config([]), "scripts/arm.sh": LIST_LINES_BASE}, extra=("--list-lines",))
        self.assertIn(LIST_LINES_LINE, out, "the Code check run with --list-lines does not refuse the crowded shell arm: " + out)
        self.assertNotEqual(rc, 0, out)

    def test_pins_flag_prints_install_specs_from_the_standard(self):
        std = json.load(open(STANDARD, encoding="utf-8"))
        p = subprocess.run([sys.executable, RUNNER, "--pins"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        want = ["%s==%s" % (k, std["tools"][k]) for k in ("ruff", "mypy", "shellcheck-py")]
        self.assertEqual(p.stdout.split(), want)

    def test_action_path_goes_through_env(self):
        text = open(os.path.join(HERE, "action.yml"), encoding="utf-8").read()
        self.assertNotIn("${{", text.split("      run: |", 1)[1])

    def test_ruff_finding_is_red(self):
        rc, out = check({".code-check.json": config([]), "a.py": "import os\n"})
        self.assertNotEqual(rc, 0, out)
        self.assertIn("ruff", out)

    def test_standard_table_is_whole(self):
        std = json.load(open(STANDARD, encoding="utf-8"))
        self.assertTrue(std["languages"])
        for name, row in std["languages"].items():
            self.assertTrue(row["extensions"] or row["shebangs"], name)
            for layer in std["layers"]:
                self.assertIn(layer, row, name)
                self.assertTrue(row["gold"][layer], name)
                cell = row[layer]
                self.assertEqual(len({"run", "skip"} & set(cell)), 1, name)
                self.assertLessEqual(set(cell), {"run", "skip"} | ({"select"} if "run" in cell else set()), name)
                if "skip" in cell:
                    self.assertTrue(cell["skip"].strip() and "\n" not in cell["skip"], name)
        self.assertEqual(std["languages"]["python"]["lint"].get("select"), ["F", "E9"])
        self.assertEqual(std["languages"]["astro"]["typecheck"], {"run": "astro-check"})
        for tool in ("ruff", "mypy", "shellcheck-py", "typescript", "@astrojs/check"):
            self.assertRegex(std["tools"][tool], r"^\d+\.\d+\.\d+(\.\d+)?$")

    def test_astro_file_has_a_row(self):
        rc, out = check({".code-check.json": config([]), "astro.config.mjs": ASTRO_CONFIG, "src/pages/index.astro": GOOD_ASTRO})
        self.assertNotIn("no row", out)
        self.assertIn("astro typecheck", out)

    @NEEDS_ASTRO
    def test_astro_type_error_is_red(self):
        rc, out = check({".code-check.json": config([]), "site/astro.config.mjs": ASTRO_CONFIG,
                         "site/src/pages/index.astro": BAD_ASTRO})
        self.assertNotEqual(rc, 0, out)
        self.assertIn("astro-check found problems", out)
        self.assertIn("index.astro", out)

    @NEEDS_ASTRO
    def test_astro_file_under_no_config_is_checked(self):
        rc, out = check({".code-check.json": config([]), "pages/a.astro": BAD_ASTRO})
        self.assertNotEqual(rc, 0, out)
        self.assertIn("astro-check found problems", out)

    @NEEDS_ASTRO
    def test_clean_astro_project_is_green(self):
        rc, out = check({".code-check.json": config([]), "astro.config.mjs": ASTRO_CONFIG,
                         "src/components/Card.astro": GOOD_ASTRO})
        self.assertEqual(rc, 0, out)
        self.assertIn("astro typecheck: astro-check pass", out)

    def test_npm_lockfile_matches_the_standard(self):
        std = json.load(open(STANDARD, encoding="utf-8"))
        tools = os.path.join(HERE, "tools")
        want = {k: std["tools"][k] for k in ("@astrojs/check", "typescript")}
        self.assertEqual(json.load(open(os.path.join(tools, "package.json"), encoding="utf-8"))["dependencies"], want)
        lock = json.load(open(os.path.join(tools, "package-lock.json"), encoding="utf-8"))["packages"]
        self.assertEqual(lock[""]["dependencies"], want)
        for name, version in want.items():
            self.assertEqual(lock["node_modules/" + name]["version"], version, name)

    def test_every_package_file_states_the_standard_typescript(self):
        files = pin_files(REPO)
        # Scope first: the walk must reach both the root and the tools pins, or an empty mismatch list proves nothing.
        self.assertIn("package.json", files)
        self.assertIn(os.path.join("actions", "code-check", "tools", "package.json"), files)
        stated = {f: stated_typescript(os.path.join(REPO, f)) for f in files}
        self.assertTrue(any(stated.values()), "no package file states typescript")
        mismatches = [f + " states typescript " + v for f, vs in stated.items() for v in vs if v != TS_PIN]
        overridden = {f: overridden_typescript(os.path.join(REPO, f)) for f in files}
        mismatches += [f + " pins " + key + " to " + json.dumps(v) for f, found in overridden.items() for key, v in found if v != TS_PIN]
        self.assertEqual(mismatches, [], "every typescript pin must be exactly lint/code_check_standard.json's " + TS_PIN)

    def test_agreeing_tools_package_files_state_the_standard_typescript(self):
        tools = os.path.join(REPO, "actions", "code-check", "tools")
        for name in ("package.json", "package-lock.json"):
            with self.subTest(name=name):
                stated = stated_typescript(os.path.join(tools, name))
                self.assertTrue(stated)
                self.assertEqual(set(stated), {TS_PIN})

    def test_package_file_with_no_typescript_entry_states_none(self):
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            for name, text in (("empty", "{}"), ("other", '{"dependencies": {"ruff": "0.17.3"}}')):
                path = os.path.join(d, name, "package.json")
                os.makedirs(os.path.dirname(path))
                with open(path, "w", encoding="utf-8") as f:
                    f.write(text)
                with self.subTest(name=name):
                    self.assertEqual(stated_typescript(path), [])

    def test_format_layer_waits_for_o2(self):
        std = json.load(open(STANDARD, encoding="utf-8"))
        for name, row in std["languages"].items():
            self.assertNotIn("run", row["format"], name)

    @NEEDS_TSC
    def test_mjs_import_of_missing_relative_file_is_red(self):
        rc, out = check({".code-check.json": config([]),
                         "app.mjs": 'import { x } from "./gone.mjs";\nexport default x;\n'})
        self.assertEqual(rc, 1, out)
        self.assertIn("app.mjs", out)
        self.assertIn("gone.mjs", out)
        # A .jsx file alone, with no .mjs beside it: it must be read, not passed over as having nothing to run.
        rc, out = check({".code-check.json": config([]),
                         "page.jsx": 'import App from "./gone.jsx";\nexport default () => <App />;\n'})
        self.assertEqual(rc, 1, out)
        self.assertTrue(one_line_with(out, "page.jsx", "gone.jsx"), "the broken .jsx import is not named:\n" + out)

    @NEEDS_TSC
    def test_mjs_named_import_the_sibling_does_not_export_is_red(self):
        rc, out = check({".code-check.json": config([]), "lib.mjs": "export const a = 1;\n",
                         "app.mjs": 'import { b } from "./lib.mjs";\nexport default b;\n',
                         "page.jsx": 'import { c } from "./lib.mjs";\nexport default () => <p>{c}</p>;\n',
                         "index.jsx": "export const a = 1;\n",
                         "sub/p.jsx": 'import { nope } from "..";\nexport default () => <p>{nope}</p>;\n'})
        self.assertEqual(rc, 1, out)
        self.assertIn("app.mjs", out)
        self.assertIn("lib.mjs", out)
        self.assertTrue(one_line_with(out, "page.jsx", "lib.mjs"), "the missing export in the .jsx file is not named:\n" + out)
        self.assertTrue(one_line_with(out, "sub/p.jsx", "nope"), 'the missing export of ".." is not named:\n' + out)

    @NEEDS_TSC
    def test_mjs_side_effect_import_of_missing_file_is_red(self):
        rc, out = check({".code-check.json": config([]), "app.mjs": 'import "./gone.mjs";\n'})
        self.assertEqual(rc, 1, out)
        self.assertIn("app.mjs", out)
        self.assertIn("gone.mjs", out)

    @NEEDS_TSC
    def test_mjs_imports_that_resolve_or_are_out_of_scope_are_green(self):
        # Node builtins, a bare package that is not installed, a JSON file with an import attribute, a .cjs file by
        # default import, and a type error (checkJs reports it; the import check drops it): none is a broken import.
        # A .jsx file is bundled, not run by Node: markup, a JSON import with no attribute, an extensionless import and an
        # import of a stylesheet or image that exists pass.
        view = ('import React from "react";\n'
                'import data from "./d.json";\n'
                'import View from "./view";\n'
                'import "./page.css";\n'
                'import logo from "./logo.svg";\n'
                'import raw from "./logo.svg?raw";\n'
                'const n = 1;\nn.foo;\n'
                'export default () => <View data={data} react={React}><p>Don\'t {n}{logo}{raw}</p></View>;\n')
        rc, out = check({".code-check.json": config([]), "d.json": '{"a": 1}\n',
                         "view.jsx": "export default ({ children }) => <div>{children}</div>;\n", "page.jsx": view,
                         "page.css": "p {}\n", "logo.svg": "<svg/>\n",
                         "c.cjs": "module.exports = { a: 1 };\n",
                         "app.mjs": ('import fs from "node:fs";\n'
                                     'import x from "somepkg";\n'
                                     'import data from "./d.json" with { type: "json" };\n'
                                     'import c from "./c.cjs";\n'
                                     'const n = 1;\nn.foo;\n'
                                     'export { fs, x, data, c };\n')})
        self.assertIn("javascript typecheck: mjs-imports pass", out, out)
        self.assertEqual(rc, 0, out)

    @NEEDS_TSC
    def test_broken_import_in_js_or_cjs_is_not_checked(self):
        rc, out = check({".code-check.json": config([]),
                         "app.js": 'import { x } from "./gone.js";\nexport default x;\n',
                         "app.cjs": 'const { y } = require("./gone.cjs");\nmodule.exports = y;\n'})
        self.assertTrue(one_line_with(out, "javascript typecheck: skipped", ".js"),
                        "no line says that .js and .cjs are not read:\n" + out)
        self.assertEqual(rc, 0, out)

    def test_mjs_import_check_fails_closed_when_tsc_cannot_start(self):
        # No tsc on PATH: a clean .mjs must still be red, since the import check cannot say that it is clean.
        rc, out = check({".code-check.json": config([]), "lib.mjs": "export const a = 1;\n",
                         "app.mjs": 'import { a } from "./lib.mjs";\nexport default a;\n'}, PATH=path_with("git"))
        self.assertEqual(rc, 1, out)
        self.assertIn("could not", out)

    def test_mjs_import_check_whose_tsc_exits_1_with_no_stdout_is_red(self):
        # tsc fails and writes only to stderr: no diagnostic on stdout, so the import check cannot call the .mjs clean.
        shim = path_shim("tsc", "echo 'tsc: failed before it checked the file' >&2\nexit 1")
        rc, out = check({".code-check.json": config([]), "app.mjs": "export const a = 1;\n"},
                        PATH=shim + os.pathsep + os.environ["PATH"])
        self.assertEqual(rc, 1, out)
        self.assertIn("printed no diagnostics", out)

    @NEEDS_TSC
    def test_mjs_extensionless_import_of_a_sibling_is_red(self):
        # Node 22 rejects "./lib" for lib.mjs: the specifier needs its extension (TS2835).
        rc, out = check({".code-check.json": config([]), "lib.mjs": "export const a = 1;\n",
                         "app.mjs": 'import { a } from "./lib";\nexport default a;\n'})
        self.assertEqual(rc, 1, out)
        self.assertIn("app.mjs", out)
        self.assertIn("TS2835", out)

    @NEEDS_TSC
    def test_mjs_extensionless_import_of_a_missing_file_is_red(self):
        # Node 22 rejects "./nope" before it looks for the file: the specifier needs its extension (TS2834).
        rc, out = check({".code-check.json": config([]), "app.mjs": 'import { a } from "./nope";\nexport default a;\n'})
        self.assertEqual(rc, 1, out)
        self.assertIn("app.mjs", out)
        self.assertIn("TS2834", out)

    @NEEDS_TSC
    def test_mjs_import_of_a_directory_is_red(self):
        # Node 22 rejects "./dir" for a folder with an index.mjs: a directory is not a module (TS2834).
        rc, out = check({".code-check.json": config([]), "dir/index.mjs": "export const q = 1;\n",
                         "app.mjs": 'import { q } from "./dir";\nexport default q;\n'})
        self.assertEqual(rc, 1, out)
        self.assertIn("app.mjs", out)
        self.assertIn("TS2834", out)

    @NEEDS_TSC
    def test_mjs_type_annotation_is_red(self):
        # Node 22 cannot parse a type annotation in a .mjs file (TS8010).
        rc, out = check({".code-check.json": config([]), "app.mjs": "const x: number = 1;\nexport default x;\n"})
        self.assertEqual(rc, 1, out)
        self.assertIn("app.mjs", out)
        self.assertIn("TS8010", out)

    @NEEDS_TSC
    def test_mjs_type_assertion_is_red(self):
        # Node 22 cannot parse an `as` assertion in a .mjs file (TS8016).
        rc, out = check({".code-check.json": config([]),
                         "app.mjs": "const z = 1;\nconst y = z as number;\nexport default y;\n"})
        self.assertEqual(rc, 1, out)
        self.assertIn("app.mjs", out)
        self.assertIn("TS8016", out)

    @NEEDS_TSC
    def test_mjs_ts_only_forms_are_each_red_by_their_code(self):
        # Node 22 cannot parse these in a .mjs file: `satisfies` is TS8037; enum, interface and import type are TS8006.
        # Each form has its own file, so each output row must name that file and its code.
        forms = {"sat.mjs": ("const c = {} satisfies object;\nexport default c;\n", "TS8037"),
                 "en.mjs": ("enum E {}\n", "TS8006"),
                 "ifc.mjs": ("interface I {}\n", "TS8006"),
                 "it.mjs": ('import type { X } from "./x.mjs";\n', "TS8006"),
                 # JSX no bundler can build. An unclosed fragment also prints TS1005.
                 "tag.jsx": ("export default () => <div></span>;\n", "TS17002"),
                 "two.jsx": ("export default () => {\n  return <a/><b/>;\n};\n", "TS2657"),
                 "frag.jsx": ("export default () => <>\n", "TS1005")}
        _, out = check({".code-check.json": config([]), "x.mjs": "export class X {}\n",
                        **{name: text for name, (text, _) in forms.items()}})
        for name, (_, code) in forms.items():
            with self.subTest(form=name):
                self.assertTrue(one_line_with(out, name, code), "%s: no %s row in:\n%s" % (name, code, out))

    @NEEDS_TSC
    def test_mjs_jsdoc_type_annotation_is_green(self):
        # The control for the two cases above: a JSDoc type is plain comment syntax to Node, so it stays green.
        rc, out = check({".code-check.json": config([]),
                         "app.mjs": "/** @type {number} */\nconst x = 1;\nexport default x;\n"})
        self.assertIn("javascript typecheck: mjs-imports pass", out, out)
        self.assertEqual(rc, 0, out)

    @NEEDS_TSC
    def test_npm_notice_on_stderr_is_not_an_mjs_problem(self):
        # The shim fakes the npm update notice that npm prints on stderr when CI is unset. A .mjs with only a type
        # error stays green: the notice is no diagnostic, and it is not a problem.
        real = shutil.which("tsc")
        self.assertIsNotNone(real, "tsc not on PATH")
        shim = path_shim("tsc", "echo 'npm notice New minor version of npm available' >&2\nexec %s \"$@\"" % shlex.quote(real))
        rc, out = check({".code-check.json": config([]), "app.mjs": "const n = 1;\nn.foo;\nexport default n;\n"},
                        PATH=shim + os.pathsep + os.environ["PATH"], unset=("CI",))
        self.assertIn("javascript typecheck: mjs-imports pass", out, out)
        self.assertEqual(rc, 0, out)

    def test_mjs_command_line_stays_under_the_shim_limit(self):
        # Shape only, no tsc and no files on disk: the command run_mjs_imports builds for many .mjs files, with the launcher
        # CI and the action use (CODE_CHECK_TOOLS unset). Every command must stay under CMD_LIMIT, so the file list does not
        # ride on it. A fix that chunks the list passes here; one that drops files is for the verdict case to catch.
        names = mjs_names(300)
        self.assertGreater(len(" ".join(names)), CMD_LIMIT, "fixture too small to probe the limit")
        plan = mjs_plan(names)
        self.assertIsNotNone(plan)
        longest = max(len(subprocess.list2cmdline(cmd)) for cmd in mjs_commands(plan))
        self.assertLess(longest, CMD_LIMIT,
                        "the tsc command for %d .mjs files is %d characters, over the %d cmd.exe allows: the file list rides on the command line"
                        % (len(names), longest, CMD_LIMIT))

    def test_mjs_plan_for_few_or_no_files_is_short_or_none(self):
        # The control for the case above: a few .mjs files stay under the limit, and a list with no .mjs file plans nothing.
        few = mjs_plan(mjs_names(3))
        self.assertIsNotNone(few)
        for cmd in mjs_commands(few):
            self.assertLess(len(subprocess.list2cmdline(cmd)), CMD_LIMIT)
        self.assertIsNone(mjs_plan(["b.cjs", "lib/a.js"]))

    @NEEDS_TSC
    def test_mjs_verdict_is_the_same_with_many_files(self):
        # End to end: a broken import in the file that sorts last is named with TS2307, with few tracked .mjs files and with
        # many. On Windows the long list alone reads "printed no diagnostics", which names no file.
        broken = {".code-check.json": config([]), "zz_broken.mjs": 'import { x } from "./gone.mjs";\nexport default x;\n'}
        many = dict(broken)
        many.update({n: "export const v = 1;\n" for n in mjs_names(300)})
        for label, files in (("few", broken), ("many", many)):
            with self.subTest(files=label):
                rc, out = check(files)
                self.assertEqual(rc, 1, out)
                self.assertTrue(one_line_with(out, "zz_broken.mjs", "TS2307"), out)


NARRATED = "# fixed on 2026-10-28\n"
NARRATED_FN = "def add(a: int, b: int) -> int:\n    # fixed on 2026-10-28\n    return a + b\n"
WHY_FN = ("def add(a: int, b: int) -> int:\n"
          "    # the cache key must hold the user id, so two users never share rows\n    return a + b\n")


def one_line_with(out, *needles):
    return any(all(n in row for n in needles) for row in out.splitlines())


def mjs_names(n):
    """n tracked .mjs paths under one deep folder. At n=300 their joined paths pass CMD_LIMIT."""
    return ["src/modules/feature_%03d/component_%03d.mjs" % (i // 10, i) for i in range(n)]


def mjs_plan(names):
    """The mjs-imports plan run_mjs_imports builds over names, with CODE_CHECK_TOOLS unset: the npx launch the action uses."""
    with mock.patch.dict(os.environ):
        os.environ.pop("CODE_CHECK_TOOLS", None)
        return code_check.run_mjs_imports({"std": code_check.load_standard(), "files": names, "found": {}, "modules": []})


def mjs_commands(plan):
    """The command lines of a plan: one, or a list of them when a plan splits its files. execute reads the same two shapes."""
    cmd = plan[1]
    return cmd if cmd and isinstance(cmd[0], list) else [cmd]


def path_with(*tools):
    """A PATH folder that holds only the named tools from this machine. Returns the folder. On Windows a link named `git` cannot
    start (a start by name finds only `<name>.exe`), so each tool there is a stand-in that runs the real program, with its .cmd twin."""
    folder = tempfile.mkdtemp(dir=RUN_FOLDER)
    for tool in tools:
        real = shutil.which(tool)
        if os.name == "nt":
            _test_standin.write_standin(folder, tool, '#!/bin/sh\nexec "%s" "$@"\n' % real.replace("\\", "/"))
        else:
            os.symlink(real, os.path.join(folder, tool))
    return folder


def path_shim(name, body):
    """A PATH folder holding one stand-in `name`, an sh script of `body`, with its .cmd twin on Windows (lint/_test_standin.py)."""
    folder = tempfile.mkdtemp(dir=RUN_FOLDER)
    _test_standin.write_standin(folder, name, "#!/bin/sh\n" + body + "\n")
    return folder


def npx_reaches_registry():
    # On Windows npx is npx.CMD, which subprocess does not find by its bare name, so resolve it through PATH first.
    npx = shutil.which("npx")
    if not npx:
        return False
    try:
        p = subprocess.run([npx, "--yes", "-p", "typescript@" + TS_PIN, "tsc", "--version"],
                           capture_output=True, timeout=180)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return p.returncode == 0


def needs_npx(test):
    """Runs the test where npx reaches the registry; skips it elsewhere, and fails it under CI."""
    @functools.wraps(test)
    def run(self):
        if npx_reaches_registry():
            return test(self)
        if os.environ.get("CI"):
            self.fail("npx cannot reach the npm registry; CI must reach it")
        self.skipTest("npx cannot reach the npm registry")
    return run


def fetch_fails(message):
    """A stand-in body for a tool that cannot be fetched: every call, --version included, exits 1 with the message on stderr only,
    as pipx or npx does with no route to the index."""
    return 'echo "%s" >&2\nexit 1' % message


def started_fails_on_stderr(message):
    """A stand-in body for a tool that started: --version exits 0, and the check exits 1 with the message on stderr and nothing on stdout."""
    return 'case "$*" in *--version*) exit 0 ;; esac\necho "%s" >&2\nexit 1' % message


def finding(line):
    """A stand-in body for a tool that ran and reported one finding: --version exits 0, and the check prints that line and exits 1."""
    return 'case "$*" in *--version*) exit 0 ;; esac\necho "%s"\nexit 1' % line


CLEAN_RUN = "exit 0"


def stand_in_path(pipx=None, npx=None):
    """-> (PATH, calls file). The PATH holds a pipx and an npx stand-in, then git, which the runner reads the tree with; no real pipx
    or npx is on it. Each stand-in answers a call by the tool the call names: pipx and npx map a tool (ruff, mypy, shellcheck-py for
    pipx; typescript for npx) to its sh body, and a call that names no mapped tool exits 0 silently. Every call is appended to the
    calls file, so a case can show that the tool was asked for at all."""
    folder = tempfile.mkdtemp(dir=RUN_FOLDER)
    calls = os.path.join(folder, "calls.txt")
    for shim, tools in (("pipx", pipx or {}), ("npx", npx or {})):
        arms = "".join("*%s==*|*%s@*) %s ;;\n" % (tool, tool, body) for tool, body in tools.items())
        _test_standin.write_standin(folder, shim, '#!/bin/sh\necho "%s $*" >> "%s"\ncase "$*" in\n%s*) exit 0 ;;\nesac\n'
                                    % (shim, calls.replace("\\", "/"), arms))
    return os.pathsep.join([folder, path_with("git")]), calls


def asked(calls):
    """What the stand-ins were asked, one call a line; empty when no stand-in ran."""
    if not os.path.exists(calls):
        return ""
    with open(calls, encoding="utf-8") as f:
        return f.read()


class CodeCheckCouldNotStart(unittest.TestCase):
    """A pinned tool that cannot be fetched (pipx or npx with no route to the index) reads `could not start`, the marker ci-job reads
    as unknown, and never `found problems`. A tool that started keeps its FAIL whatever it printed, and a tool that ran and found
    something still fails the check when another tool could not start. Each case shows its tool was asked for first."""

    def test_ruff_that_cannot_be_fetched_reads_could_not_start(self):
        path, calls = stand_in_path(pipx={"ruff": fetch_fails("Could not fetch index")})
        rc, out = check({".code-check.json": config([]), "a.py": GOOD_PY}, path_tools=False, PATH=path)
        self.assertIn("ruff==", asked(calls), "pipx was never asked for ruff, so the case proves nothing: " + out)
        self.assertIn("ruff could not start: ", out, out)
        self.assertNotIn("found problems", out, out)
        self.assertNotEqual(rc, 0, out)

    def test_mypy_that_cannot_be_fetched_reads_could_not_start(self):
        path, calls = stand_in_path(pipx={"ruff": CLEAN_RUN, "mypy": fetch_fails("ERROR: no route to the index")})
        rc, out = check({".code-check.json": config(["a.py"]), "a.py": GOOD_PY}, path_tools=False, PATH=path)
        self.assertIn("mypy==", asked(calls), "pipx was never asked for mypy, so the case proves nothing: " + out)
        self.assertIn("mypy could not start: ", out, out)
        self.assertNotIn("found problems", out, out)
        self.assertNotEqual(rc, 0, out)

    def test_shellcheck_that_cannot_be_fetched_reads_could_not_start(self):
        path, calls = stand_in_path(pipx={"shellcheck-py": fetch_fails("Connection refused")})
        rc, out = check({".code-check.json": config([]), "a.sh": "#!/bin/sh\necho hi\n"}, path_tools=False, PATH=path)
        self.assertIn("shellcheck-py==", asked(calls), "pipx was never asked for shellcheck, so the case proves nothing: " + out)
        self.assertIn("shellcheck could not start: ", out, out)
        self.assertNotIn("found problems", out, out)
        self.assertNotEqual(rc, 0, out)

    def test_typescript_that_npx_cannot_fetch_reads_could_not_start(self):
        path, calls = stand_in_path(npx={"typescript": fetch_fails("npm ERR! network request failed")})
        rc, out = check({".code-check.json": config([]), "lib.mjs": "export const a = 1;\n"}, path_tools=False, PATH=path)
        self.assertIn("typescript@", asked(calls), "npx was never asked for typescript, so the case proves nothing: " + out)
        self.assertIn("mjs-imports could not start: ", out, out)
        self.assertNotIn("found problems", out, out)
        self.assertNotEqual(rc, 0, out)

    def test_a_ruff_finding_from_a_started_tool_is_red(self):  # control: a tool that ran and found a problem still fails
        path, calls = stand_in_path(pipx={"ruff": finding("a.py:1:8: F401 'os' imported but unused")})
        rc, out = check({".code-check.json": config([]), "a.py": "import os\n"}, path_tools=False, PATH=path)
        self.assertIn("ruff==", asked(calls), out)
        self.assertEqual(rc, 1, out)
        self.assertIn("ruff found problems", out, out)
        self.assertIn("F401", out, out)

    def test_a_started_tool_that_fails_on_stderr_only_is_still_red(self):  # control: --version passes, so the tool started
        path, calls = stand_in_path(pipx={"ruff": started_fails_on_stderr("error: invalid configuration")})
        rc, out = check({".code-check.json": config([]), "a.py": GOOD_PY}, path_tools=False, PATH=path)
        self.assertIn("ruff==", asked(calls), out)
        self.assertEqual(rc, 1, out)
        self.assertIn("ruff found problems", out, out)
        self.assertNotIn("could not start", out, out)

    def test_a_clean_ruff_through_pipx_is_green(self):  # control
        path, calls = stand_in_path(pipx={"ruff": CLEAN_RUN})
        rc, out = check({".code-check.json": config([]), "a.py": GOOD_PY}, path_tools=False, PATH=path)
        self.assertIn("ruff==", asked(calls), out)
        self.assertEqual(rc, 0, out)
        self.assertIn("ruff pass", out, out)

    def test_a_tool_that_cannot_start_does_not_hide_another_tools_finding(self):  # control: one miss does not drop the other finding
        path, calls = stand_in_path(pipx={"ruff": fetch_fails("Could not fetch index"),
                                          "mypy": finding("a.py:1: error: Incompatible return value type [return-value]")})
        rc, out = check({".code-check.json": config(["a.py"]), "a.py": GOOD_PY}, path_tools=False, PATH=path)
        self.assertIn("mypy==", asked(calls), out)
        self.assertEqual(rc, 1, out)
        self.assertIn("mypy found problems", out, out)


# A bare except (E722) is in ruff's default set and in neither F nor E9, so it shows which set ran.
STYLE_PY = "def f():\n    try:\n        pass\n    except:\n        pass\n"
UNDEFINED_PY = "print(nope)\n"


class RuffRuleSet(unittest.TestCase):
    """The shared set F, E9 runs only where no tracked ruff config names select, extend-select, ignore or extend-ignore."""

    def ran(self, files, rc_want):
        rc, out = check({".code-check.json": config([]), **files})
        self.assertEqual(rc, rc_want, out)
        return out

    def said(self, out):
        """The runner's own lines, without ruff's output or the ::error copies of it."""
        return "\n".join(row for row in out.splitlines() if row.startswith("code-check:"))

    def shared_line(self, out):
        self.assertTrue(one_line_with(self.said(out), "ruff", "F", "E9"), "no line says the shared set ran:\n" + out)

    def own_line(self, out, name):
        self.assertTrue(one_line_with(self.said(out), "ruff", name), "no line says %s chose the set:\n%s" % (name, out))
        self.assertFalse(one_line_with(self.said(out), "E9"), "a line says the shared set ran:\n" + out)

    def test_no_config_runs_the_shared_set_and_passes_a_style_matter(self):
        self.shared_line(self.ran({"a.py": STYLE_PY}, 0))

    def test_no_config_still_fails_an_undefined_name(self):
        out = self.ran({"a.py": UNDEFINED_PY}, 1)
        self.assertIn("F821", out)
        self.shared_line(out)

    def test_configs_that_name_no_set_run_the_shared_set(self):
        unused = "import os\n" + STYLE_PY  # F401 is in the shared set, so only the per-file line lets this pass.
        for name, text, source in (("pyproject.toml", '[project]\nname = "x"\nversion = "1"\n', STYLE_PY),
                                   ("ruff.toml", "line-length = 120\n", STYLE_PY),
                                   ("ruff.toml", '[lint.per-file-ignores]\n"a.py" = ["F401"]\n', unused),
                                   ("docs/pyproject.toml", "[project\n", STYLE_PY)):  # does not parse, names no ruff
            with self.subTest(config=name, text=text):
                self.shared_line(self.ran({name: text, "a.py": source}, 0))

    def test_own_ignore_is_kept(self):
        for name, text, key in (("ruff.toml", '[lint]\nignore = ["F401"]\n', "lint.ignore"),
                                ("pyproject.toml", '[tool.ruff]\nextend-ignore = ["F401"]\n', "extend-ignore")):
            with self.subTest(key=key):
                out = self.ran({name: text, "a.py": "import os\n"}, 0)
                self.own_line(out, name)
                self.assertTrue(one_line_with(self.said(out), name, key), "no line names %s:\n%s" % (key, out))

    def test_own_wider_select_is_kept(self):
        out = self.ran({"ruff.toml": 'select = ["E", "F"]\n', "a.py": STYLE_PY}, 1)
        self.assertIn("E722", out)
        self.own_line(out, "ruff.toml")

    def test_own_narrower_select_is_kept(self):
        out = self.ran({"pyproject.toml": '[tool.ruff.lint]\nselect = ["E9"]\n', "a.py": UNDEFINED_PY}, 0)
        self.own_line(out, "pyproject.toml")

    def test_own_extend_select_alone_is_left_untouched(self):
        out = self.ran({".ruff.toml": '[lint]\nextend-select = ["B"]\n', "a.py": STYLE_PY}, 1)
        self.assertIn("E722", out)
        self.own_line(out, ".ruff.toml")

    def test_nested_config_with_a_select_is_left_untouched(self):
        out = self.ran({"sub/pyproject.toml": '[tool.ruff]\nselect = ["E", "F"]\n', "sub/b.py": STYLE_PY}, 1)
        self.assertIn("E722", out)
        self.own_line(out, "sub/pyproject.toml")

    def test_select_in_an_extended_file_is_kept(self):
        out = self.ran({"ruff.toml": 'extend = "base.toml"\n', "base.toml": 'select = ["E", "F"]\n', "a.py": STYLE_PY}, 1)
        self.assertIn("E722", out)
        self.own_line(out, "base.toml")

    def test_config_that_does_not_parse_fails_and_is_named(self):
        # No Python sits under docs/, so ruff itself never reads these files.
        for name, text in (("docs/ruff.toml", "select = [\n"), ("docs/pyproject.toml", "[tool.ruff\n")):
            with self.subTest(config=name):
                out = self.ran({name: text, "a.py": GOOD_PY}, 1)
                self.assertTrue(one_line_with(out, name), out)


class CodeCheckCommandLineLength(unittest.TestCase):
    """Windows refuses a command line past 32,767 characters (hooks/limits.json, row windows-cmdline-chars), so ruff and shellcheck
    over every tracked file must start in more than one piece once the list is long. The launch is stubbed: each start records its
    command line, so the case reads what the tool would have been handed and never runs a tool."""

    def starts_for(self, runner, key, ext):
        sys.path.insert(0, os.path.join(REPO, "hooks"))
        try:
            import limits
        finally:
            sys.path.pop(0)
        names = ["services/billing/module_%04d/handlers/file_%04d.%s" % (i // 10, i, ext) for i in range(1100)]
        lines = []

        def record(cmd, cwd, text=True):
            lines.append(list(cmd))
            return subprocess.CompletedProcess(cmd, 0, "", "")
        with mock.patch.dict(os.environ):
            os.environ.pop("CODE_CHECK_TOOLS", None)
            plan = runner({"std": code_check.load_standard(), "files": [], "found": {key: names}, "modules": []})
        with mock.patch.object(code_check, "sh", record):
            problems = code_check.execute(plan[0], plan[1], ".", *plan[2:])
        return names, lines, problems, int(limits.limit("windows-cmdline-chars"))

    def assert_fits(self, runner, key, ext):
        names, lines, problems, limit = self.starts_for(runner, key, ext)
        wanted = set(names)
        self.assertEqual(problems, [])
        self.assertGreater(len(lines), 1, "one start took all 1,100 paths")
        longest = max(len(subprocess.list2cmdline(c)) for c in lines)
        self.assertLess(longest, limit, "a start's command line is %d characters, past the %d limit" % (longest, limit))
        self.assertEqual([a for c in lines for a in c if a in wanted], names, "a path was dropped, repeated or reordered")

    def test_ruff_over_1100_paths_starts_in_pieces_that_fit(self):
        self.assert_fits(code_check.run_ruff, "python", "py")

    def test_shellcheck_over_1100_paths_starts_in_pieces_that_fit(self):
        self.assert_fits(code_check.run_shellcheck, "shell", "sh")

    def test_a_short_list_starts_once(self):  # control: a list that fits is not cut
        with mock.patch.dict(os.environ):
            os.environ.pop("CODE_CHECK_TOOLS", None)
            plan = code_check.run_ruff({"std": code_check.load_standard(), "files": [], "found": {"python": ["a.py", "b.py"]}, "modules": []})
        starts = plan[1] if plan[1] and isinstance(plan[1][0], list) else [plan[1]]
        self.assertEqual(len(starts), 1)
        self.assertEqual(starts[0][-2:], ["a.py", "b.py"])


class CodeCheckFileListing(unittest.TestCase):
    """A file listing that git cannot read is unknown, never a PASS: with no file list the check would pass having checked nothing.
    The control is the same files in a repo, whose listing reads, and that one passes."""

    def test_a_root_that_is_not_a_repo_is_not_a_pass(self):
        # Scope first: the run folder is no repo, so git ls-files fails there, and that failure is all the case probes.
        probe = subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=RUN_FOLDER, capture_output=True)
        self.assertNotEqual(probe.returncode, 0, "the run folder is inside a repo, so no listing fails and the case proves nothing")
        rc, out = check({".code-check.json": config([]), "a.py": GOOD_PY}, repo=False)
        self.assertNotEqual(rc, 0, out)
        self.assertNotIn("Traceback", out, out)
        self.assertNotIn("code-check: PASS", out, out)
        self.assertTrue("code-check: FAIL" in out or one_line_with(out, "ls-files"), "the listing failed and the check did not say so: " + out)

    def test_the_same_files_in_a_repo_are_green(self):  # control: the listing reads, so the same files pass
        rc, out = check({".code-check.json": config([]), "a.py": GOOD_PY})
        self.assertEqual(rc, 0, out)
        self.assertIn("code-check: PASS", out, out)


class ShimLaunch(unittest.TestCase):
    """sh() starts a launcher that PATH holds only as a .cmd shim, as npx is on Windows (npx.cmd, no npx.exe). CreateProcess
    tries a bare name with .exe only, so sh() must resolve the name on PATH first. The control starts the same shim by full path."""

    def setUp(self):
        self.shim_dir = path_shim("fakel", "echo ok\nexit 0")
        self.cwd = tempfile.mkdtemp(dir=RUN_FOLDER)
        patch = mock.patch.dict(os.environ, {"PATH": self.shim_dir + os.pathsep + os.environ.get("PATH", "")})
        patch.start()
        self.addCleanup(patch.stop)

    def resolved_fakel(self):
        found = shutil.which("fakel") or ""
        # Scope first: PATH resolves fakel to the shim in this folder, so a failure after this is sh()'s alone.
        self.assertEqual(os.path.normcase(os.path.dirname(found)), os.path.normcase(self.shim_dir),
                         "PATH does not resolve fakel to the shim")
        return found

    def test_sh_starts_a_launcher_that_exists_only_as_a_cmd_shim(self):
        self.resolved_fakel()
        try:
            p = code_check.sh(["fakel"], self.cwd)
        except FileNotFoundError as e:
            self.fail("sh() could not start fakel, a launcher PATH holds only as a .cmd shim: %s" % e)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("ok", p.stdout)

    def test_sh_starts_the_same_shim_given_its_full_path(self):
        # Control: by full path the shim starts, so the case above fails on name resolution and nothing else.
        p = code_check.sh([self.resolved_fakel()], self.cwd)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("ok", p.stdout)


class CommentCheck(unittest.TestCase):
    def assertSkipped(self, out):
        rows = [r for r in out.splitlines() if "comment check: skipped" in r]
        self.assertTrue(rows, out)
        self.assertTrue(rows[0].split("comment check: skipped", 1)[1].strip(" ,:;-()"), "no reason: " + out)

    def test_added_narrating_comment_is_red_and_names_the_line(self):
        rc, out = check({"a.py": NARRATED_FN}, base_files={".code-check.json": config(["a.py"]), "a.py": GOOD_PY})
        self.assertNotEqual(rc, 0, out)
        self.assertTrue(one_line_with(out, "a.py:2", "2026-10-28"), out)

    def test_added_why_comment_is_green(self):
        rc, out = check({"a.py": WHY_FN}, base_files={".code-check.json": config(["a.py"]), "a.py": GOOD_PY})
        self.assertEqual(rc, 0, out)

    def test_narrating_comment_already_in_base_is_green(self):
        base = {".code-check.json": config(["a.py"]), "a.py": NARRATED + GOOD_PY}
        rc, out = check({"a.py": NARRATED + GOOD_PY + "\n\nSCALE = 2\n"}, base_files=base)
        self.assertEqual(rc, 0, out)

    def test_narrating_comment_under_excluded_folders_is_green(self):
        base = {".code-check.json": config([], ["vendor/", "third_party/"]), "a.py": GOOD_PY}
        head = {"vendor/x.py": NARRATED + GOOD_PY, "third_party/y.py": NARRATED + GOOD_PY}
        rc, out = check(head, base_files=base)
        self.assertEqual(rc, 0, out)

    def test_narrating_comment_outside_excluded_folders_is_red_and_only_it_is_named(self):
        base = {".code-check.json": config([], ["vendor/", "third_party/"]), "a.py": GOOD_PY}
        head = {"vendor/x.py": NARRATED + GOOD_PY, "third_party/y.py": NARRATED + GOOD_PY, "a.py": NARRATED_FN}
        rc, out = check(head, base_files=base)
        self.assertNotEqual(rc, 0, out)
        self.assertTrue(one_line_with(out, "a.py:2", "2026-10-28"), out)
        self.assertNotIn("vendor/x.py", out)
        self.assertNotIn("third_party/y.py", out)

    def test_no_base_passed_skips_the_comment_check_with_a_reason(self):
        rc, out = check({".code-check.json": config([]), "a.py": NARRATED + GOOD_PY}, send_base=False)
        self.assertEqual(rc, 0, out)
        self.assertSkipped(out)

    def test_base_not_in_clone_is_unknown_not_red(self):
        rc, out = check({".code-check.json": config([]), "a.py": NARRATED + GOOD_PY}, base="1" * 40)
        self.assertEqual(rc, 0, out)
        self.assertTrue(one_line_with(out, "comment check", "unknown"), out)

    def test_zero_sha_base_skips_the_comment_check(self):
        rc, out = check({".code-check.json": config([]), "a.py": NARRATED + GOOD_PY}, base="0" * 40)
        self.assertEqual(rc, 0, out)
        self.assertSkipped(out)

    def test_round_comment_is_named_when_another_python_file_does_not_parse(self):
        base = {".code-check.json": config(["a.py"]), "a.py": GOOD_PY}
        head = {"a.py": "def add(a: int, b: int) -> int:\n    # fixed in round 2\n    return a + b\n",
                "b.py": "def broken(:\n"}
        rc, out = check(head, base_files=base)
        self.assertNotEqual(rc, 0, out)
        self.assertTrue(one_line_with(out, "a.py:2", "round 2"), out)

    def test_round_comment_in_an_extensionless_python_script_is_red(self):
        base = {".code-check.json": config([]), "bin/tool": "#!/usr/bin/env python3\nprint(1)\n"}
        head = {"bin/tool": "#!/usr/bin/env python3\n# fixed in round 2\nprint(1)\n"}
        rc, out = check(head, base_files=base)
        self.assertNotEqual(rc, 0, out)
        self.assertTrue(one_line_with(out, "bin/tool:2", "round 2"), out)


JS_BASE = "const a = 1;\n"
JS_HIT = "const a = 1;\n// fixed in round 2\n"
SWIFT_BASE = "let a = 1\n"
SWIFT_HIT = "let a = 1\n// fixed on 2026-10-28\n"
ASTRO_HIT = ("---\n// fixed in round 2\ninterface Props { title: string }\n"
             "const { title } = Astro.props;\nconst n: number = 2;\n---\n<h2>{title} {n}</h2>\n")


class CommentCheckLanguages(unittest.TestCase):
    @NEEDS_TSC
    def test_js_hit_is_red_and_names_the_line(self):
        rc, out = check({"app.js": JS_HIT}, base_files={".code-check.json": config([]), "app.js": JS_BASE})
        self.assertNotEqual(rc, 0, out)
        self.assertTrue(one_line_with(out, "app.js:2", "round 2"), out)

    def test_swift_hit_is_red_and_names_the_line(self):
        rc, out = check({"Thing.swift": SWIFT_HIT},
                        base_files={".code-check.json": config([]), "Thing.swift": SWIFT_BASE})
        self.assertNotEqual(rc, 0, out)
        self.assertTrue(one_line_with(out, "Thing.swift:2", "2026-10-28"), out)

    @NEEDS_ASTRO
    def test_astro_frontmatter_hit_is_red_and_names_the_line(self):
        base = {".code-check.json": config([]), "astro.config.mjs": ASTRO_CONFIG, "src/pages/index.astro": GOOD_ASTRO}
        rc, out = check({"src/pages/index.astro": ASTRO_HIT}, base_files=base)
        self.assertNotEqual(rc, 0, out)
        self.assertTrue(one_line_with(out, "index.astro:2", "round 2"), out)

    @needs_npx
    def test_js_hit_is_red_through_npx_without_tools_on_path(self):
        rc, out = check({"app.js": JS_HIT}, base_files={".code-check.json": config([]), "app.js": JS_BASE},
                        path_tools=False)
        self.assertNotEqual(rc, 0, out)
        self.assertTrue(one_line_with(out, "app.js:2", "round 2"), out)

    def test_no_npx_is_red_and_says_the_comment_check_could_not_run(self):
        base = {".code-check.json": config([]), "app.js": JS_BASE}
        rc, out = check({"app.js": JS_HIT}, base_files=base, path_tools=False, PATH=path_with("git"))
        self.assertEqual(rc, 1, out)
        self.assertIn("comment check could not run", out)


# P7 (decision test-practices P7, assert the scope before the subject). The Code check runs the scope-before-subject check
# when .code-check.json sets scope_before_subject (off by default). A row is `<path>:<line>: scope-before-subject: ...`, on the
# guard's `if` line. Each case first asserts the Code check reached the JS file, then the subject: the row, or a clean run.
SCOPE_KEY = "scope_before_subject"
SCOPE_ROW = "scope-before-subject: "
SCOPE_ON = config([], **{SCOPE_KEY: True})
MARK = "tests/mark.test.js"
MARK_LINE = '    assert.equal(await page.locator(".mark").first().textContent(), "New");'


def src(*lines):
    return "\n".join(lines) + "\n"


# Red: the guard sits on line 2, and its absent path reaches the test's end with no assert run.
GUARD_TRUTHY = src('test("mark shows", async ({ page }) => {', '  if (await page.locator(".mark").count()) {', MARK_LINE, '  }', '});')
RED_GT_ZERO = src('test("mark shows", async ({ page }) => {', '  if ((await page.locator(".mark").count()) > 0) {', MARK_LINE, '  }', '});')
RED_EQ_ZERO_RETURN = src('test("mark shows", async ({ page }) => {', '  if ((await page.locator(".mark").count()) === 0) return;', MARK_LINE, '});')
RED_NOT_COUNT_RETURN = src('test("mark shows", async ({ page }) => {', '  if (!(await page.locator(".mark").count())) return;', MARK_LINE, '});')
RED_VISIBLE = src('test("mark shows", async ({ page }) => {', '  if (await page.locator(".mark").isVisible()) {', MARK_LINE, '  }', '});')
RED_QUERY = src('test("mark shows", async ({ page }) => {', '  if (document.querySelector(".mark")) {',
                '    assert.equal(document.querySelector(".mark").textContent, "New");', '  }', '});')
RED_FOR_OF_ALL = src('test("rows read", async ({ page }) => {', '  for (const row of await page.locator(".row").all()) {',
                     '    assert.ok((await row.textContent()).trim());', '  }', '});')
RED_FOR_COUNT = src('test("rows read", async ({ page }) => {', '  for (let i = 0; i < (await page.locator(".row").count()); i++) {',
                    '    assert.ok((await page.locator(".row").nth(i).textContent()).trim());', '  }', '});')
# A lone quote in JSX text must not open a string that hides the probe on line 3.
RED_JSX_QUOTE = src("const label = <p>Don't</p>;", 'test("mark shows", async ({ page }) => {',
                    '  if (await page.locator(".mark").count()) {', MARK_LINE, '  }', '});')

# Green: the subject is scoped first, or both paths assert, or the probe is only text, or the file is not a test.
CLEAN_MUST_HAVE = src('test("mark shows", async ({ page }) => {', '  await mustHave(page, ".mark", "mark");',
                      '  if (await page.locator(".mark").count()) {', MARK_LINE, '  }', '});')
CLEAN_COUNT_BEFORE_LOOP = src('test("rows read", async ({ page }) => {',
                              '  assert.ok((await page.locator(".row").count()) > 0, "no rows to read");',
                              '  for (const row of await page.locator(".row").all()) {',
                              '    assert.ok((await row.textContent()).trim());', '  }', '});')
CLEAN_STATE_BEFORE_AFTER = src('test("dirty files clear", async ({ page }) => {',
                               '  assert.equal(await page.locator(".dirty").count(), 0, "the files were not clean before the act");',
                               '  await page.locator(".save").click();',
                               '  assert.equal(await page.locator(".dirty").count(), 1, "the act did not apply");', '});')
CLEAN_HELPER_RETURN = src('const markName = async (page, it) => {', '  const m = card(page, it).locator(".newmark");',
                          '  if ((await m.count()) === 0) return null;', '  return m.first().evaluate((el) => el.textContent.trim());', '};')
CLEAN_EITHER_OR = src('test("empty state", async ({ page }) => {', '  if (await page.locator(".mark").isVisible()) {',
                      '    assert.equal(await page.locator(".mark").textContent(), "New");', '    return;', '  }',
                      '  assert.equal(await page.locator(".empty").textContent(), "none");', '});')
CLEAN_ELSE_ASSERTS = src('test("mark or empty", async ({ page }) => {', '  if (await page.locator(".mark").count()) {', MARK_LINE,
                         '  } else {', '    assert.equal(await page.locator(".empty").count(), 1, "no empty note");', '  }', '});')
CLEAN_PLAIN_TRUTHY = src('test("page opens", async () => {', '  const page = await openPage();', '  if (!page) return;',
                         '  assert.equal(await page.title(), "Waiting");', '});')
CLEAN_IN_STRING = src('test("the note is quoted", async ({ page }) => {',
                      '  const note = "if (await page.locator(\'.mark\').count()) { assert.ok(true); }";',
                      '  assert.equal(note.length > 0, true, "the note is empty");', '});')
CLEAN_IN_COMMENT = src('test("the guard is quoted", async ({ page }) => {',
                       '  // if (await page.locator(".mark").count()) { assert.ok(true); }',
                       '  assert.equal(await page.locator(".mark").count(), 1, "no mark");', '});')
CLEAN_IN_TEMPLATE = src('test("the guard is quoted", async ({ page }) => {', '  const doc = `', 'if (await page.locator(".mark").count()) {',
                        '  assert.ok(true);', '}', '`;', '  assert.ok(doc.includes("if"), "the template lost its text");', '});')
CLEAN_SCOPE_OK = src('test("mark shows if present", async ({ page }) => {',
                     '  if (await page.locator(".mark").count()) { // scope-ok: the mark is optional, and the mark test asserts it',
                     MARK_LINE, '  }', '});')
CLEAN_LOOP_NO_ASSERT = src('test("the rail is read", async ({ page }) => {', '  const count = await page.locator(".prail > button").count();',
                           '  const out = [];', '  for (let i = 0; i < count; i++) {',
                           '    out.push(await page.locator(".prail > button").nth(i).textContent());', '  }',
                           '  assert.equal(out.length, count, "the rail was read short");', '});')
# P7 finding F1: a guard's key is its subject. A header with no string literal keyed the guard on its first word (`await`),
# and a selector that is a substring of an earlier selector counted as the same selector.
RED_KEY_AWAIT = src('test("rows read", async ({ page }) => {', '  assert.equal(await page.title(), "Index");',
                    '  const rows = page.locator(".row");', '  if (await rows.count()) {',
                    '    assert.ok((await rows.first().textContent()).trim());', '  }', '});')
RED_KEY_SUBSTRING = src('test("items read", async ({ page }) => {',
                        '  assert.equal(await page.locator(".item-count").textContent(), "3");',
                        '  if (await page.locator(".item").count()) {',
                        '    assert.ok((await page.locator(".item").first().textContent()).trim());', '  }', '});')
CLEAN_KEY_SAME_VARIABLE = src('test("rows read", async ({ page }) => {', '  const rows = page.locator(".row");',
                              '  assert.ok((await rows.count()) > 0, "no rows");', '  if (await rows.count()) {',
                              '    assert.ok((await rows.first().textContent()).trim());', '  }', '});')
CLEAN_KEY_EXACT_SELECTOR = src('test("items read", async ({ page }) => {',
                               '  assert.equal(await page.locator(".item-count").textContent(), "3");',
                               '  assert.equal(await page.locator(".item").count(), 3, "no items");',
                               '  if (await page.locator(".item").count()) {',
                               '    assert.ok((await page.locator(".item").first().textContent()).trim());', '  }', '});')
# P7 finding F2: an assert after a guard clears it only when the guard's body returns or throws (the either/or shape).
# An assert after it on another subject does not, so the absent path reaches the test's end with nothing asserted.
RED_LATER_OTHER_SUBJECT = src('test("mark shows", async ({ page }) => {', '  if (await page.locator(".mark").count()) {', MARK_LINE,
                              '  }', '  assert.equal(await page.locator(".title").textContent(), "Mark");', '});')
CLEAN_EITHER_OR_THROW = src('test("mark or empty", async ({ page }) => {', '  if (await page.locator(".mark").count()) {', MARK_LINE,
                            '    throw new Error("the mark is the check");', '  }',
                            '  assert.equal(await page.locator(".empty").textContent(), "none");', '});')
# P7 finding F3: an `if` that follows an `else` was skipped, so an `else if` guard was never judged.
RED_ELSE_IF = src('test("mark or empty", async ({ page }) => {', '  if (await page.locator(".empty").count()) {',
                  '    assert.equal(await page.locator(".empty").textContent(), "none");',
                  '  } else if (await page.locator(".mark").count()) {', MARK_LINE, '  }', '});')
CLEAN_ELSE_IF_ELSE_ASSERTS = src('test("mark, empty, or other", async ({ page }) => {', '  if (await page.locator(".empty").count()) {',
                                 '    assert.equal(await page.locator(".empty").textContent(), "none");',
                                 '  } else if (await page.locator(".mark").count()) {', MARK_LINE,
                                 '  } else {', '    assert.equal(await page.locator(".other").count(), 0, "neither shown");',
                                 '  }', '});')
# P7 finding F4: the `=== 0` form read only a bare-return body, so an absent body that logs, with an else that asserts, passed.
RED_ABSENT_BODY_LOGS = src('test("rows read", async ({ page }) => {', '  if ((await page.locator(".row").count()) === 0) {',
                           '    console.log("no rows");', '  } else {',
                           '    assert.ok((await page.locator(".row").first().textContent()).trim());', '  }', '});')
CLEAN_ABSENT_BODY_ASSERTS = src('test("rows or none", async ({ page }) => {', '  if ((await page.locator(".row").count()) === 0) {',
                                '    assert.equal(await page.locator(".empty").textContent(), "none");', '  } else {',
                                '    assert.ok((await page.locator(".row").first().textContent()).trim());', '  }', '});')
# P7 trap, finding F8: a `//` or `/*` inside a string on the guard's line is text, so it must not hide the probe after it.
RED_SLASHSLASH_IN_STRING = src('test("mark shows", async ({ page }) => {',
                               '  const base = "http://localhost"; if (await page.locator(".mark").count()) {', MARK_LINE,
                               '  }', '});')
RED_SLASHSTAR_IN_STRING = src('test("mark shows", async ({ page }) => {',
                              '  const glob = "src/*.mjs"; if (await page.locator(".mark").count()) {', MARK_LINE,
                              '  }', '});')


class ScopeBeforeSubjectCheck(unittest.TestCase):
    def reached_js(self, out):
        self.assertIn("code-check: javascript", out, "the Code check did not reach the JS file, so its verdict says nothing: " + out)

    def assert_flagged(self, rc, out, path, line):
        self.reached_js(out)
        self.assertTrue(one_line_with(out, "%s:%d:" % (path, line), SCOPE_ROW.strip()),
                        "the Code check did not flag the guard at %s:%d: %s" % (path, line, out))
        self.assertNotEqual(rc, 0, out)

    def assert_clean(self, rc, out):
        self.reached_js(out)
        self.assertNotIn(SCOPE_ROW, out, "the Code check flagged a guard it should pass: " + out)
        self.assertEqual(rc, 0, out)

    def assert_rows(self, rows):
        """Each row is (label, source, line): the line the Code check must flag, or None for a clean control."""
        for label, text, line in rows:
            with self.subTest(label):
                rc, out = check({MARK: text}, base_files={".code-check.json": SCOPE_ON})
                if line is None:
                    self.assert_clean(rc, out)
                else:
                    self.assert_flagged(rc, out, MARK, line)

    @needs_npx
    def test_count_truthy_guard_with_assert_is_red(self):
        """A bare count guards the only assert. Its absent path reaches the test's end with no assert, so an empty page passes."""
        rc, out = check({MARK: GUARD_TRUTHY}, base_files={".code-check.json": SCOPE_ON})
        self.assert_flagged(rc, out, MARK, 2)

    @needs_npx
    def test_count_greater_than_zero_guard_is_red(self):
        rc, out = check({MARK: RED_GT_ZERO}, base_files={".code-check.json": SCOPE_ON})
        self.assert_flagged(rc, out, MARK, 2)

    @needs_npx
    def test_count_equals_zero_early_return_before_asserts_is_red(self):
        """The absent path returns with no assert run, and the asserts after it are never reached."""
        rc, out = check({MARK: RED_EQ_ZERO_RETURN}, base_files={".code-check.json": SCOPE_ON})
        self.assert_flagged(rc, out, MARK, 2)

    @needs_npx
    def test_not_count_early_return_before_asserts_is_red(self):
        rc, out = check({MARK: RED_NOT_COUNT_RETURN}, base_files={".code-check.json": SCOPE_ON})
        self.assert_flagged(rc, out, MARK, 2)

    @needs_npx
    def test_is_visible_guard_with_assert_is_red(self):
        rc, out = check({MARK: RED_VISIBLE}, base_files={".code-check.json": SCOPE_ON})
        self.assert_flagged(rc, out, MARK, 2)

    @needs_npx
    def test_query_selector_guard_with_assert_is_red(self):
        rc, out = check({MARK: RED_QUERY}, base_files={".code-check.json": SCOPE_ON})
        self.assert_flagged(rc, out, MARK, 2)

    @needs_npx
    def test_for_of_await_all_loop_with_assert_is_red(self):
        """An empty list runs the loop's assert zero times, and the test passes with nothing read."""
        rc, out = check({MARK: RED_FOR_OF_ALL}, base_files={".code-check.json": SCOPE_ON})
        self.assert_flagged(rc, out, MARK, 2)

    @needs_npx
    def test_c_style_loop_over_await_count_with_assert_is_red(self):
        rc, out = check({MARK: RED_FOR_COUNT}, base_files={".code-check.json": SCOPE_ON})
        self.assert_flagged(rc, out, MARK, 2)

    @needs_npx
    def test_jsx_lone_quote_does_not_hide_a_later_probe_is_red(self):
        """The apostrophe in JSX text is no string start, so the probe on line 3 is still found."""
        rc, out = check({MARK: RED_JSX_QUOTE}, base_files={".code-check.json": SCOPE_ON})
        self.assert_flagged(rc, out, MARK, 3)

    @NEEDS_TSC
    @needs_npx
    def test_mjs_count_truthy_guard_is_red(self):
        """The repo's tests are .mjs, so the test-path rule must read that suffix as well as .js."""
        rc, out = check({"tests/page.test.mjs": GUARD_TRUTHY}, base_files={".code-check.json": SCOPE_ON})
        self.assert_flagged(rc, out, "tests/page.test.mjs", 2)

    @needs_npx
    def test_scope_asserted_by_must_have_is_green(self):
        """mustHave on the same selector comes before the guard, so the guard is not vacuous."""
        rc, out = check({MARK: CLEAN_MUST_HAVE}, base_files={".code-check.json": SCOPE_ON})
        self.assert_clean(rc, out)

    @needs_npx
    def test_count_scope_before_loop_is_green(self):
        """The count is asserted non-empty before the loop, so the loop's asserts are known to run."""
        rc, out = check({MARK: CLEAN_COUNT_BEFORE_LOOP}, base_files={".code-check.json": SCOPE_ON})
        self.assert_clean(rc, out)

    @needs_npx
    def test_state_asserted_before_and_after_the_act_is_green(self):
        """The files are asserted clean before the act, and the act is asserted after it."""
        rc, out = check({MARK: CLEAN_STATE_BEFORE_AFTER}, base_files={".code-check.json": SCOPE_ON})
        self.assert_clean(rc, out)

    @needs_npx
    def test_helper_early_return_with_nothing_asserted_is_green(self):
        """A helper returns null on a zero count and asserts nothing, so no assert is made vacuous."""
        rc, out = check({MARK: CLEAN_HELPER_RETURN}, base_files={".code-check.json": SCOPE_ON})
        self.assert_clean(rc, out)

    @needs_npx
    def test_either_or_body_with_asserts_on_both_paths_is_green(self):
        rc, out = check({MARK: CLEAN_EITHER_OR}, base_files={".code-check.json": SCOPE_ON})
        self.assert_clean(rc, out)

    @needs_npx
    def test_else_branch_that_asserts_is_green(self):
        rc, out = check({MARK: CLEAN_ELSE_ASSERTS}, base_files={".code-check.json": SCOPE_ON})
        self.assert_clean(rc, out)

    @needs_npx
    def test_plain_truthiness_guard_is_green(self):
        rc, out = check({MARK: CLEAN_PLAIN_TRUTHY}, base_files={".code-check.json": SCOPE_ON})
        self.assert_clean(rc, out)

    @needs_npx
    def test_probe_inside_a_string_is_green(self):
        rc, out = check({MARK: CLEAN_IN_STRING}, base_files={".code-check.json": SCOPE_ON})
        self.assert_clean(rc, out)

    @needs_npx
    def test_probe_inside_a_comment_is_green(self):
        rc, out = check({MARK: CLEAN_IN_COMMENT}, base_files={".code-check.json": SCOPE_ON})
        self.assert_clean(rc, out)

    @needs_npx
    def test_probe_inside_a_template_literal_is_green(self):
        rc, out = check({MARK: CLEAN_IN_TEMPLATE}, base_files={".code-check.json": SCOPE_ON})
        self.assert_clean(rc, out)

    @needs_npx
    def test_scope_ok_marker_on_the_if_line_is_green(self):
        rc, out = check({MARK: CLEAN_SCOPE_OK}, base_files={".code-check.json": SCOPE_ON})
        self.assert_clean(rc, out)

    @needs_npx
    def test_loop_over_probed_count_without_assert_is_green(self):
        """The loop only collects, and the assert after it is on the subject."""
        rc, out = check({MARK: CLEAN_LOOP_NO_ASSERT}, base_files={".code-check.json": SCOPE_ON})
        self.assert_clean(rc, out)

    @needs_npx
    def test_non_test_file_with_the_probe_is_green(self):
        rc, out = check({"src/app.js": GUARD_TRUTHY}, base_files={".code-check.json": SCOPE_ON})
        self.assert_clean(rc, out)

    @needs_npx
    def test_guard_already_in_base_is_green(self):
        """Added lines only: the guard was in the base, and the change adds an unrelated line."""
        rc, out = check({MARK: GUARD_TRUTHY + 'const note = "grew";\n'},
                        base_files={".code-check.json": SCOPE_ON, MARK: GUARD_TRUTHY})
        self.assert_clean(rc, out)

    @needs_npx
    def test_switch_off_judges_no_guard(self):
        """Control: with the key absent (off by default), the same guard gets no row."""
        rc, out = check({MARK: GUARD_TRUTHY}, base_files={".code-check.json": config([])})
        self.assert_clean(rc, out)

    @needs_npx
    def test_earlier_assert_clears_a_guard_only_when_it_names_the_guards_subject(self):
        """A guard's key is its subject. An assert on another subject does not clear it, even one with `await` in it, or a
        longer selector that holds the guard's selector. An assert on the same subject, by variable or by exact selector, does."""
        self.assert_rows([
            ("no literal in the header, another await assert above", RED_KEY_AWAIT, 4),
            ("guard selector is a substring of an earlier selector", RED_KEY_SUBSTRING, 3),
            ("same subject held in a variable, asserted above", CLEAN_KEY_SAME_VARIABLE, None),
            ("exact selector asserted above a longer selector", CLEAN_KEY_EXACT_SELECTOR, None),
        ])

    @needs_npx
    def test_later_assert_on_another_subject_does_not_clear_a_guard(self):
        """An assert after a guard clears it only when the guard's body returns or throws. When the later assert is on
        another subject, the absent path still reaches the test's end with nothing asserted."""
        self.assert_rows([
            ("guard body asserts, then an assert on another subject follows", RED_LATER_OTHER_SUBJECT, 2),
            ("either/or: the guard body asserts, then throws", CLEAN_EITHER_OR_THROW, None),
        ])

    @needs_npx
    def test_else_if_guard_is_judged_like_a_plain_if(self):
        """An `if` that follows an `else` is a guard too. Its absent path reaches the test's end with no assert, so it is
        flagged as a plain `if` with the same body is."""
        self.assert_rows([
            ("else if guards an assert, with no else after it", RED_ELSE_IF, 4),
            ("else if guards an assert, and the final else asserts", CLEAN_ELSE_IF_ELSE_ASSERTS, None),
        ])

    @needs_npx
    def test_absent_form_asserts_on_its_absent_path(self):
        """The `=== 0` guard's body is the absent path. An else that asserts runs only when rows are there, so an empty
        list passes with nothing asserted, unless the absent body asserts too."""
        self.assert_rows([
            ("absent body logs, the else asserts", RED_ABSENT_BODY_LOGS, 2),
            ("absent body asserts the empty state, the else asserts the rows", CLEAN_ABSENT_BODY_ASSERTS, None),
        ])

    @needs_npx
    def test_comment_opener_inside_a_string_does_not_hide_a_later_probe(self):
        """A `//` or `/*` inside a string on the guard's line is text. The probe after it on that line is still found."""
        self.assert_rows([
            ("a // in a string, before the probe on the same line", RED_SLASHSLASH_IN_STRING, 2),
            ("a /* in a string, before the probe on the same line", RED_SLASHSTAR_IN_STRING, 2),
        ])


# The edit each red row ends with, after ". To clear it: ".
HISTORY_EDIT = ("set fetch-depth: 0 on this job's checkout step (in a public repo, add filter: blob:none to keep it quick). "
                "After a force push the old commit is gone: the next push clears it")
REFETCH_EDIT = "rerun this job; if it fails again, remove filter: blob:none from its checkout step"
FILE_EDIT = ("mend the named file so that it parses and is UTF-8; if the file is right, the reader in claude-settings "
             "lint/check_comment_narration.py is wrong, so report it there")
COPY_EDIT = "use the whole action: swlshiv/claude-settings/actions/code-check@stable"
ERROR = "::error title=code-check::"
BASE_UNKNOWN = "code-check: base unknown: "
# Swift needs no tool on PATH, and the comment check reads it, so these cases run with no ruff, mypy or tsc.
SWIFT_NEXT = "let a = 1\nlet b = 2\n"
SWIFT_REPO = {".code-check.json": config([]), "a.swift": SWIFT_BASE}
NOT_UTF8 = b"// \xff\n"


class UnknownIsRedInCI(unittest.TestCase):
    """Decision ci-unknown-is-red: with env CI set, each read the Code check could not make ends the run red, on a row that
    says what could not be read and the edit that clears it. Without CI the same read prints unknown and fails nothing.
    An event with nothing to judge says `skipped` and stays green."""

    def assert_red(self, rc, out, start, edit, says=""):
        rows = [r for r in out.splitlines() if r.startswith(ERROR + start)]
        self.assertTrue(rows, "no red row starts %r, so an unknown read ends green:\n%s" % (start, out))
        self.assertIn(says, rows[0], out)
        self.assertTrue(rows[0].endswith(". To clear it: " + edit), "the row names another edit, or none:\n" + rows[0])
        self.assertNotEqual(rc, 0, out)

    def assert_printed_only(self, rc, out, *needles):
        self.assertTrue(one_line_with(out, *needles), "no line holds %r:\n%s" % (needles, out))
        self.assertNotIn(ERROR, out, out)
        self.assertEqual(rc, 0, out)

    def test_base_missing_from_a_shallow_clone(self):
        files = {"a.swift": SWIFT_NEXT}
        rc, out = check(files, base_files={".code-check.json": SCOPE_ON, "a.swift": SWIFT_BASE}, shallow=True, CI="true")
        for start, says in (("comment check: unknown, ", ""),
                            ("code-check: list shrink check unknown: base ", "is not in this clone"),
                            ("scope-before-subject check: unknown, ", "")):
            with self.subTest(row=start):
                self.assert_red(rc, out, start, HISTORY_EDIT, says)
        rc, out = check(files, base_files={".code-check.json": SCOPE_ON, "a.swift": SWIFT_BASE}, shallow=True)
        for needles in (("comment check: unknown",), ("list shrink check unknown: base", "is not in this clone"),
                        ("scope-before-subject check: unknown",)):
            with self.subTest(without_ci=needles[0]):
                self.assert_printed_only(rc, out, *needles)

    def test_main_missing_from_the_clone(self):
        base = {".code-check.json": config([])}
        rc, out = check({"b.swift": SWIFT_BASE}, base_files=base, main="1" * 40, CI="true")
        self.assert_red(rc, out, "code-check: list shrink check unknown: main ", HISTORY_EDIT, "is not in this clone")
        rc, out = check({"b.swift": SWIFT_BASE}, base_files=base, main="1" * 40)
        self.assert_printed_only(rc, out, "list shrink check unknown: main", "is not in this clone")

    def test_main_with_no_merge_base(self):
        rc, out = check({"b.swift": SWIFT_BASE}, base_files=SWIFT_REPO, main_files={"c.swift": SWIFT_BASE},
                        orphan=True, CI="true")
        self.assert_red(rc, out, "code-check: list shrink check unknown: main ", HISTORY_EDIT, "shares no merge-base with HEAD")

    def test_comment_check_on_a_base_with_no_merge_base(self):
        rc, out = check({"a.swift": SWIFT_NEXT}, base_files=SWIFT_REPO, orphan=True, CI="true")
        self.assert_red(rc, out, "comment check: unknown, ", HISTORY_EDIT)

    def test_added_file_that_is_not_utf8_reds_the_comment_check(self):
        rc, out = check({"bad.swift": NOT_UTF8}, base_files=SWIFT_REPO, CI="true")
        self.assert_red(rc, out, "comment check: unknown, ", FILE_EDIT, "bad.swift: cannot read")

    def test_added_test_file_that_is_not_utf8_reds_the_scope_check(self):
        rc, out = check({MARK: b"// \xff\nconst a = 1;\n"}, base_files={".code-check.json": SCOPE_ON}, CI="true")
        self.assert_red(rc, out, "scope-before-subject check: unknown, ", FILE_EDIT, MARK)

    def test_helper_missing_from_the_copy_of_the_action(self):
        gone = os.path.join(RUN_FOLDER, "no-such-copy", "gone_check.py")
        base = "1" * 40
        calls = (("comment check: unknown, ", "COMMENT_CHECK", gone, code_check.comment_check),
                 ("list-lines check: unknown, ", "LIST_LINES_CHECK", gone, code_check.list_lines_check),
                 ("scope-before-subject check: unknown, ", "lint_homes", lambda: None, code_check.scope_before_subject_check))
        for start, name, stand_in, call in calls:
            with self.subTest(row=start), mock.patch.dict(os.environ, {"CI": "true"}), \
                    mock.patch.object(code_check, name, stand_in):
                rows = call(RUN_FOLDER, base, [])
                self.assertEqual(len(rows), 1, "a helper the copy lacks returns no failure: %r" % rows)
                self.assertTrue(rows[0].startswith(start), rows[0])
                self.assertIn("is not in this copy of the action. To clear it: ", rows[0])
                self.assertTrue(rows[0].endswith(". To clear it: " + COPY_EDIT), rows[0])

    def test_the_actions_own_unread_standard_names_the_copy_edit(self):
        standard = os.path.normpath(STANDARD)
        helper = os.path.join(tempfile.mkdtemp(dir=RUN_FOLDER), "standin_check.py")
        with open(helper, "w", encoding="utf-8") as f:
            f.write("import sys\nprint(%r, file=sys.stderr)\nsys.exit(2)\n"
                    % ("UNKNOWN: %s: cannot read: no such file (base HEAD)" % standard))
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            git(d, "init", "-q", "-b", "main")
            git(d, "commit", "-qm", "base", "--allow-empty")
            with mock.patch.dict(os.environ, {"CI": "true"}), mock.patch.object(code_check, "COMMENT_CHECK", helper):
                rows = code_check.comment_check(d, head(d), [])
        self.assertEqual(len(rows), 1, "an unread standard returns no failure: %r" % rows)
        self.assertTrue(rows[0].endswith(". To clear it: " + COPY_EDIT), rows[0])

    def test_old_file_that_cannot_be_fetched_names_the_refetch_edit(self):
        base = {".code-check.json": config(["a.py", "b.py"]), "a.swift": SWIFT_BASE}
        files = {".code-check.json": config(["a.py"]), "a.swift": SWIFT_NEXT}
        rc, out = check(files, base_files=base, blobless=True, reachable=False, CI="true")
        for start in ("comment check: unknown, ", "list shrink check unknown: base "):
            with self.subTest(row=start):
                self.assert_red(rc, out, start, REFETCH_EDIT)

    def test_empty_base_on_a_pull_request_or_queue_run_is_red_once(self):
        # compliance_probes holds the one value that gives the action its base on each event.
        import compliance_probes
        for event in ("pull_request", "merge_group"):
            with self.subTest(event=event):
                rc, out = check({"a.swift": SWIFT_BASE}, send_base=False, CI="true", GITHUB_EVENT_NAME=event)
                self.assert_red(rc, out, BASE_UNKNOWN, "under this step's with:, set base: " + compliance_probes.CI_BASE_VALUE,
                                "a %s run has a base commit, and this call passed none" % event)
                self.assertEqual(len([r for r in out.splitlines() if r.startswith(BASE_UNKNOWN)]), 1, out)

    def test_list_lines_with_a_missing_base_names_the_check_and_the_edit(self):
        rc, out = check({"a.swift": SWIFT_BASE}, base="1" * 40, extra=("--list-lines",), CI="true")
        self.assert_red(rc, out, "list-lines check: unknown, ", HISTORY_EDIT, "not in this clone")

    def assert_skipped(self, rc, out):
        for row in ("comment check: skipped, no base commit, so there is no added line to judge",
                    "scope-before-subject check: skipped, no base commit, so there is no added line to judge",
                    "list-lines check: skipped, no base commit, so there is no added line to judge",
                    "code-check: list shrink check against base: skipped, no base commit to compare with",
                    "code-check: list shrink check against main: skipped, no main commit to compare with"):
            with self.subTest(row=row):
                self.assertIn(row, out.splitlines(), out)
        self.assertNotIn("unknown", out, out)
        self.assertEqual(rc, 0, out)

    def test_event_with_no_base_says_skipped_and_stays_green(self):
        files = {".code-check.json": SCOPE_ON, "a.swift": SWIFT_BASE}
        # main as the action sends it when the event names no default branch.
        for event, base, main in (("schedule", None, "origin/"), ("workflow_dispatch", None, None), ("push", "0" * 40, None),
                                  ("push", None, None)):
            with self.subTest(event=event, base=base, main=main):
                rc, out = check(files, base=base, main=main, send_base=base is not None, extra=("--list-lines",),
                                CI="true", GITHUB_EVENT_NAME=event)
                self.assert_skipped(rc, out)

    def test_full_read_passes(self):
        rc, out = check({"a.swift": SWIFT_NEXT}, base_files=SWIFT_REPO, main="HEAD~1", CI="true",
                        GITHUB_EVENT_NAME="pull_request")
        self.assertIn("comment check: pass", out.splitlines(), out)
        self.assertNotIn("unknown", out, out)
        self.assertEqual(rc, 0, out)


def tearDownModule():
    shutil.rmtree(RUN_FOLDER, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
