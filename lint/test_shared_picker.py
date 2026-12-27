#!/usr/bin/env python3
"""Cases for lint/shared_picker.py, the shared test picker. Standard library only.

    python3 lint/test_shared_picker.py

Each case plants a small git repo and drives the command line on it. Most use the profile `ios_adblock`, so the suite
names are ones that profile's parts match: chrome/test/*.test.mjs, tests/*.test.mjs, tests/test_strict_sync.mjs and the
listed tests/test_<name>.sh. The scanner, declared-read and empty-answer cases are those of ios-adblock's
tests/test_tests_for.sh. The Python cases use the profile `home`: tools/test_*.py, web/*.test.js and the add-ons'
tests/test_*.py. The `last_resort` cases use `mailaudit`, whose row has that key.
"""
import os
import posixpath
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _test_temp  # noqa: E402
import shared_picker  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "shared_picker.py")
RUN_FOLDER = _test_temp.run_folder()  # test-temp-standard (one run folder per test run)
ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}

LEAF = "export const leaf = 1;\n"
SH_HEAD = '#!/usr/bin/env bash\nroot=$(cd "$(dirname "$0")/.." && pwd)\n'
IN_CHROME = SH_HEAD + 'cd "$root/chrome" || exit 1\n'


def src(name):
    return f"chrome/src/{name}.js"


def suite(name):
    return f"chrome/test/{name}.test.mjs"


def imports(name):
    return f"import {{ leaf }} from '../src/{name}.js';\n"


def plant(files):
    root = tempfile.mkdtemp(dir=RUN_FOLDER)
    for path, text in files.items():
        full = os.path.join(root, *path.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
    for argv in (["git", "init", "-q"], ["git", "add", "-A"]):
        subprocess.run(argv, cwd=root, env=ENV, check=True)
    return root


def pick(root, *paths, env=None, cwd=None, profile="ios_adblock"):
    argv = [sys.executable, TOOL, "--profile", profile]
    if root is not None:
        argv += ["--root", root]
    return subprocess.run(argv + list(paths), cwd=cwd or RUN_FOLDER, env=env or ENV, capture_output=True, text=True)


def make_unreadable(path):
    """A tracked file that no read returns. Root reads through mode 0, so there it becomes a link to a file that fails."""
    os.chmod(path, 0)
    if os.access(path, os.R_OK):
        os.remove(path)
        os.symlink("/proc/self/mem", path)


def one_js(name, text, direct=True):
    """A source and one suite that holds `text`."""
    return ({src(name): LEAF, suite(name): text}, src(name), [suite(name)] if direct else [], [])


def one_sh(text, name="leaf", direct=True, suite_path="tests/test_strictmode.sh"):
    return ({src(name): LEAF, suite_path: text}, src(name), [suite_path] if direct else [], [])


DECLARED = "tests/declared.test.mjs"
DECLARING = {
    DECLARED: "// reads: data/d1.txt docs/**/*.html\nexport const ok = 1;\n",
    "data/d1.txt": "x\n", "docs/a/b/page.html": "x\n",
}

# name -> (files, the path asked, the suites that name the file, the suites that only reach it)
TABLE = {
    # JavaScript reading
    "slashes_in_a_string_are_no_comment": one_js(
        "j1", "const url = 'https://ads.example.test/list'; " + imports("j1")),
    "block_opener_in_a_string_is_no_comment": one_js("j2", "const glob = '/* not a comment'; " + imports("j2")),
    "import_inside_a_template_names_nothing": one_js(
        "j3", "const sample = `\n" + imports("j3") + "`;\nexport const s = sample;\n", direct=False),
    "block_opener_in_a_template_is_no_comment": one_js(
        "j4", "const block = `\n/* this opener is only text\n`;\n" + imports("j4")),
    "lone_apostrophe_in_a_js_comment": one_js("j5", "// the browser's copy, not a string\n" + imports("j5")),
    "importer_past_20000_lines": one_js(
        "l1", "".join(f"// filler line {i}\n" for i in range(20000)) + imports("l1")),
    "bare_package_import_in_a_source": (
        {src("n1"): "import pkg from 'webextension-polyfill';\nexport const leaf = pkg;\n", suite("n1"): imports("n1")},
        src("n1"), [suite("n1")], []),
    # shell reading
    "shell_path_after_a_hash_in_a_string": one_sh(SH_HEAD + 'echo "#"; cat "$root/chrome/src/leaf.js"  # note\n'),
    "shell_path_in_a_comment_names_nothing": one_sh(
        SH_HEAD + "# Names $root/chrome/src/leaf.js in this comment only.\n", direct=False),
    "lone_apostrophe_in_a_shell_comment": one_sh(
        SH_HEAD + "# Don't hide the path below.\ncat \"$root/chrome/src/leaf.js\"\n"),
    "lone_apostrophe_in_shell_text": one_sh(SH_HEAD + 'echo "don\'t"\ncat "$root/chrome/src/leaf.js"\n'),
    "here_string_is_no_heredoc": one_sh(SH_HEAD + 'read -r w <<< hello\nnode "$root/chrome/src/leaf.js"\n'),
    "heredoc_body_names_nothing": one_sh(SH_HEAD + 'cat <<EOF\nnode "$root/chrome/src/leaf.js"\nEOF\n', direct=False),
    "node_root_path_before_a_semicolon": one_sh(SH_HEAD + 'node "$root/chrome/src/leaf.js";\n'),
    "node_relative_path_in_a_cd_folder": one_sh(IN_CHROME + "node src/leaf.js\n"),
    "node_token_ending_in_a_semicolon": one_sh(IN_CHROME + "node src/leaf.js;\n"),
    "node_token_ending_in_a_paren": one_sh(IN_CHROME + "(node src/leaf.js)\n"),
    "node_token_ending_in_an_ampersand": one_sh(IN_CHROME + "node src/leaf.js&\n"),
    "node_token_ending_in_a_pipe": one_sh(IN_CHROME + "node src/leaf.js|| true\n"),
    "node_glob_in_a_cd_folder": one_sh(IN_CHROME + "node src/*.js\n"),
    # declared reads, helpers and suite names
    "declared_read_picks_its_suite": (DECLARING, "data/d1.txt", [DECLARED], []),
    "declared_glob_picks_its_suite": (DECLARING, "docs/a/b/page.html", [DECLARED], []),
    "shell_declared_read_picks_its_suite": (
        {"tests/test_pin_bump.sh": SH_HEAD + "# reads: data/*.txt\n", "data/d1.txt": "x\n"},
        "data/d1.txt", ["tests/test_pin_bump.sh"], []),
    "swift_suite_gets_only_what_it_declares": (
        {"ios/Tests/RulesTests.swift": "// reads: data/d1.txt\nlet other = \"data/d2.txt\"\n",
         "data/d1.txt": "x\n", "data/d2.txt": "x\n"},
        "data/d1.txt", ["ios/Tests/RulesTests.swift"], []),
    "reads_in_a_string_or_after_code_declares_nothing": (
        {"tests/not-alone.test.mjs": "const s = `\n// reads: data/d2.txt\n`; // reads: data/d2.txt\n", "data/d2.txt": "x\n"},
        "data/d2.txt", [], []),
    "helper_picks_the_suites_that_import_it": (
        {"chrome/test/fakes.mjs": "export const fake = 1;\n", suite("help"): "import { fake } from './fakes.mjs';\n"},
        "chrome/test/fakes.mjs", [suite("help")], []),
    "strict_sync_is_a_suite": (
        {src("ss1"): LEAF, "tests/test_strict_sync.mjs": "import { leaf } from '../chrome/src/ss1.js';\n"},
        src("ss1"), ["tests/test_strict_sync.mjs"], []),
    "e2e_script_is_no_suite": (
        {src("e2"): LEAF, "chrome/test/e2e.mjs": imports("e2"), src("o"): LEAF, suite("o"): imports("o")},
        src("e2"), [], []),
    # order and depth
    "a_suite_that_names_the_file_comes_first": (
        {src("base"): LEAF, src("mid"): "import './base.js';\n",
         suite("aaa"): "import '../src/mid.js';\n", suite("zzz"): imports("base")},
        src("base"), [suite("zzz")], [suite("aaa")]),
    "a_shell_suite_that_only_reads_follows_no_import": (
        {src("base"): LEAF, src("mid"): "import './base.js';\n",
         "tests/test_strictmode.sh": SH_HEAD + 'cat "$root/chrome/src/mid.js"\n'},
        src("base"), [], []),
    "a_node_run_follows_the_imports": (
        {src("base"): LEAF, src("mid"): "import './base.js';\n",
         "tests/test_strictmode.sh": SH_HEAD + 'node "$root/chrome/src/mid.js"\n'},
        src("base"), [], ["tests/test_strictmode.sh"]),
    # data files
    "data_file_named_by_a_js_string": (
        {"data/list.json": "[]\n", suite("data"): "const at = new URL('../../data/list.json', import.meta.url);\n"},
        "data/list.json", [suite("data")], []),
    "data_file_named_by_a_shell_root_path": (
        {"data/rules.txt": "x\n", "tests/test_publish_lists.sh": SH_HEAD + 'cat "$root/data/rules.txt"\n'},
        "data/rules.txt", ["tests/test_publish_lists.sh"], []),
    # a file name with no extension, and a path that ends a template
    "a_makefile_is_a_name": (
        {"Makefile": "x\n", suite("mk"): "const f = 'Makefile';\n"}, "Makefile", [suite("mk")], []),
    "a_template_of_a_root_and_a_path_names_the_path": (
        {"worker/index.mjs": LEAF, suite("tp"): "const at = `${root}worker/index.mjs`;\n"},
        "worker/index.mjs", [suite("tp")], []),
    "a_template_of_a_root_and_a_file_with_no_folder_names_nothing": (
        {"index.mjs": LEAF, suite("tp"): "const at = `${root}index.mjs`;\n"}, "index.mjs", [], []),
    # empty answers
    "unknown_path_prints_nothing": (
        {src("a"): LEAF, suite("a"): imports("a")}, "chrome/no-such-folder/file.js", [], []),
    "a_suite_is_not_picked_for_its_own_path": (
        {src("a"): LEAF, suite("a"): imports("a")}, suite("a"), [], []),
    "a_file_no_suite_names_prints_nothing": (
        {"DESIGN.md": "x\n", "README.md": "x\n", src("a"): LEAF, suite("a"): imports("a")}, "README.md", [], []),
    "a_bare_word_is_no_name": (
        {"notes": "x\n", suite("a"): "export const kind = 'notes';\n"}, "notes", [], []),
}


def py(name):
    return f"tools/test_{name}.py"


ADDON = "addon/homeapp-push"
ADDON_TEST = ADDON + "/tests/test_push.py"
MOD = "tools/pkg/mod.py"
PKG = {"tools/pkg/__init__.py": "", MOD: "leaf = 1\n"}
DATA = "data/list.json"
BY_PATH = "open('data/list.json')\n"


def two_named(name):
    """Two tracked files that bear `name`, neither in a folder above a suite in tools/."""
    return {f"addon/homeapp-push/{name}": "x\n", f"addon/adlist-publish/{name}": "x\n"}


def one_py(files, path, direct=(py("a"),), indirect=()):
    return (files, path, list(direct), list(indirect))


def trap(text, path=DATA, extra=None):
    """`text` names nothing in one suite, and a control suite beside it names `path`."""
    files = {path: "x\n", py("trap"): text, py("ok"): "open(%r)\n" % path}
    return one_py(dict(files, **(extra or {})), path, [py("ok")])


# The rows of TABLE for Python suites, under the profile `home`.
PY_TABLE = {
    # 1. imports
    "py_import_of_a_dotted_module": one_py(dict(PKG, **{py("a"): "import pkg.mod\n"}), MOD),
    "py_import_of_a_package_names_its_init": one_py(
        dict(PKG, **{py("a"): "import pkg.mod\n"}), "tools/pkg/__init__.py"),
    "py_from_package_import_module": one_py(dict(PKG, **{py("a"): "from pkg import mod\n"}), MOD),
    "py_from_module_import_name": one_py(
        {"tools/mod.py": "leaf = 1\n", py("a"): "from mod import leaf\n"}, "tools/mod.py"),
    "py_relative_import": one_py(
        {f"{ADDON}/app/push.py": "leaf = 1\n", ADDON_TEST: "from ..app import push\n"},
        f"{ADDON}/app/push.py", [ADDON_TEST]),
    "py_import_from_a_parent_folder": one_py(
        {f"{ADDON}/app/push.py": "leaf = 1\n", ADDON_TEST: "from app import push\n"},
        f"{ADDON}/app/push.py", [ADDON_TEST]),
    "py_import_from_the_root": one_py(
        {"tools/util.py": "leaf = 1\n", ADDON_TEST: "from tools import util\n"}, "tools/util.py", [ADDON_TEST]),
    "py_import_by_an_os_path_on_sys_path": one_py(
        {f"{ADDON}/app/push.py": "leaf = 1\n", ADDON_TEST:
         "import os\nimport sys\nHERE = os.path.dirname(os.path.abspath(__file__))\n"
         "sys.path.insert(0, os.path.join(HERE, '..', 'app'))\nimport push\n"},
        f"{ADDON}/app/push.py", [ADDON_TEST]),
    "py_import_by_a_pathlib_folder_on_sys_path": one_py(
        {f"{ADDON}/app/push.py": "leaf = 1\n", ADDON_TEST:
         "import sys\nfrom pathlib import Path\nAPP = Path(__file__).resolve().parent.parent / 'app'\n"
         "sys.path.insert(0, str(APP))\nimport push\n"},
        f"{ADDON}/app/push.py", [ADDON_TEST]),
    "py_import_by_an_annotated_folder_name_on_sys_path": one_py(
        {f"{ADDON}/app/push.py": "leaf = 1\n", py("a"):
         "import sys\nfrom pathlib import Path\n"
         "APP: str = str(Path(__file__).parent.parent / 'addon' / 'homeapp-push' / 'app')\n"
         "sys.path.insert(0, APP)\nimport push\n"},
        f"{ADDON}/app/push.py"),
    "py_import_by_a_folder_added_to_sys_path": one_py(
        {f"{ADDON}/app/push.py": "leaf = 1\n", py("a"):
         "import os\nimport sys\nHERE = os.path.dirname(os.path.abspath(__file__))\n"
         "sys.path += [os.path.join(HERE, '..', 'addon', 'homeapp-push', 'app')]\nimport push\n"},
        f"{ADDON}/app/push.py"),
    "py_import_by_a_folder_that_extends_sys_path": one_py(
        {f"{ADDON}/app/push.py": "leaf = 1\n", py("a"):
         "import os\nimport sys\nHERE = os.path.dirname(os.path.abspath(__file__))\n"
         "sys.path.extend([os.path.join(HERE, '..', 'addon', 'homeapp-push', 'app')])\nimport push\n"},
        f"{ADDON}/app/push.py"),
    "py_module_that_a_suite_starts_with_dash_m": one_py(
        {"app/__init__.py": "", "app/n.py": "leaf = 1\n", py("a"):
         "import subprocess\nimport sys\nsubprocess.run([sys.executable, '-m', 'app.n'], check=True)\n"},
        "app/n.py"),
    # 2. strings and joined paths
    "py_string_path_from_the_root": one_py({DATA: "x\n", py("a"): BY_PATH}, DATA),
    "py_string_path_from_the_suite_folder": one_py(
        {"web/app.js": LEAF, py("a"): "SCRIPT = '../web/app.js'\n"}, "web/app.js"),
    "py_os_path_join_of_literals": one_py(
        dict(two_named("run.sh"), **{py("a"):
             "import os\nROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))\n"
             "SH = os.path.join(ROOT, 'addon', 'homeapp-push', 'run.sh')\n"}),
        f"{ADDON}/run.sh"),
    "py_pathlib_join_from_a_root_name": one_py(
        dict(two_named("run.sh"), **{py("a"):
             "from pathlib import Path\nROOT = Path(__file__).resolve().parent.parent\n"
             "SH = ROOT / 'addon' / 'homeapp-push' / 'run.sh'\n"}),
        f"{ADDON}/run.sh"),
    "py_pathlib_join_from_the_file_itself": one_py(
        dict(two_named("run.sh"), **{py("a"):
             "from pathlib import Path\n"
             "SH = Path(__file__).parent.parent / 'addon' / 'homeapp-push' / 'run.sh'\n"}),
        f"{ADDON}/run.sh"),
    # 3. a file name alone
    "py_bare_name_of_one_tracked_file": one_py(
        {f"{ADDON}/config.yaml": "x\n", py("a"): "NAME = 'config.yaml'\n"}, f"{ADDON}/config.yaml"),
    "py_bare_word_is_no_name": one_py(
        {"notes": "x\n", "other.txt": "x\n", py("a"): "KIND = 'notes'\n", py("ok"): "# reads: notes\n"},
        "notes", [py("ok")]),
    # 4. declared reads
    "py_declared_read": one_py({"data/d1.txt": "x\n", py("a"): "# reads: data/*.txt\n"}, "data/d1.txt"),
    "py_reads_in_a_string_or_after_code_declares_nothing": trap(
        "S = \"\"\"\n# reads: data/list.json\n\"\"\"  # reads: data/list.json\n"),
    # traps
    "py_docstring_names_nothing": trap(
        "\"\"\"data/list.json\"\"\"\n\n\ndef f():\n    \"\"\"data/list.json\"\"\"\n"),
    "py_comment_names_nothing": trap("# open('data/list.json')\nX = 1  # 'data/list.json'\n"),
    "py_hash_in_a_string_is_no_comment": one_py({DATA: "x\n", py("a"): "S = '#'; " + BY_PATH}, DATA),
    "py_lone_apostrophe_in_a_comment": one_py(
        {DATA: "x\n", py("a"): "# the browser's copy, not a string\n" + BY_PATH}, DATA),
    "py_import_inside_a_triple_quoted_string_names_nothing": one_py(
        {"tools/mod.py": "leaf = 1\n", py("a"): "SAMPLE = \"\"\"\nimport mod\n\"\"\"\n",
         py("ok"): "import mod\n"}, "tools/mod.py", [py("ok")]),
    "py_f_string_with_a_field_names_nothing": trap("name = 'x'\nP = f\"{name}/data/list.json\"\n"),
    # reach
    "py_import_is_followed_and_the_namer_comes_first": one_py(
        {"tools/base.py": "leaf = 1\n", "tools/mid.py": "import base\n",
         py("aaa"): "import mid\n", py("zzz"): "import base\n"},
        "tools/base.py", [py("zzz")], [py("aaa")]),
    "py_helper_string_names_a_data_file": one_py(
        {DATA: "x\n", "tools/test_support/load.py": BY_PATH, py("a"): "from test_support import load\n"},
        DATA, [], [py("a")]),
    "py_file_that_a_js_suite_names_is_code": one_py(
        {"tools/dep.py": "leaf = 1\n", "tools/gen.py": "import dep\n",
         "web/a.test.js": "const gen = '../tools/gen.py';\n"},
        "tools/dep.py", [], ["web/a.test.js"]),
    "py_suite_that_names_a_js_file_follows_it": one_py(
        {"web/dep.js": LEAF, "web/app.js": "import './dep.js';\n", py("a"): "SCRIPT = '../web/app.js'\n"},
        "web/dep.js", [], [py("a")]),
}


class Answers(unittest.TestCase):
    """The two steps every class of cases shares."""

    def answer(self, run):
        self.assertEqual(run.returncode, 0, "the picker did not exit 0:\n" + run.stderr[-2000:])
        return run.stdout.splitlines()

    def check(self, files, path, direct, indirect, profile="ios_adblock"):
        root = plant(files)
        missing = [p for p in direct + indirect if not os.path.isfile(os.path.join(root, p))]
        self.assertEqual(missing, [], "scope: an expected suite is not planted")
        got = self.answer(pick(root, path, profile=profile))
        self.assertEqual(sorted(got), sorted(direct + indirect), "wrong suites for " + path)
        self.assertEqual(sorted(got[:len(direct)]), sorted(direct), "a suite that does not name the file came first")

class PickCase(Answers):
    def test_reads_entry_that_matches_nothing(self):
        root = plant({DECLARED: "// reads: data/gone.txt\n", "data/d1.txt": "x\n"})
        run = pick(root, "data/d1.txt")
        self.assertEqual(run.returncode, 1, "a stale reads: entry did not exit 1:\n" + run.stdout + run.stderr[-2000:])
        self.assertIn("data/gone.txt", run.stderr, "the entry is not named")
        self.assertIn(DECLARED, run.stderr, "the suite is not named")

    def test_a_test_no_part_matches_is_named(self):
        stray = "tests/test_stray.sh"
        root = plant({src("leaf"): LEAF, stray: SH_HEAD + 'node "$root/chrome/src/leaf.js"\n',
                      src("o"): LEAF, suite("o"): imports("o")})
        run = pick(root, src("leaf"))
        self.assertEqual(self.answer(run), [], "a file no part matches was picked as a suite")
        self.assertIn(stray, run.stderr, "the test outside every part is not named on stderr")

    def unparsable(self, broken, text, good=None, profile="ios_adblock"):
        namer, named = good or (suite("a"), imports("a"))
        root = plant({src("a"): LEAF, namer: named, broken: text, "README.md": "x\n"})
        got = self.answer(pick(root, src("a"), "README.md", profile=profile))
        self.assertIn("== README.md", got, "two paths got no == heading")
        self.assertEqual(sorted(got[1:got.index("== README.md")]), sorted([namer, broken]),
                         "the unparsable suite is not beside the suite that names the file")
        self.assertEqual(got[got.index("== README.md") + 1:], [broken], "the unparsable suite is not picked for every path")

    def test_js_suite_that_does_not_parse_is_always_picked(self):
        self.unparsable(suite("broken"), "const s = `never closed\n")

    def test_shell_suite_that_does_not_parse_is_always_picked(self):
        self.unparsable("tests/test_strictmode.sh", SH_HEAD + 'echo "never closed\n')

    def test_python_suite_that_does_not_parse_is_always_picked(self):
        self.unparsable(py("broken"), "def f(:\n", (py("a"), "P = '../chrome/src/a.js'\n"), "home")

    def test_home_kit_manifest_and_sources_pick_every_kit_test(self):
        kit = "ios/HomeAppKit/"
        tests = [kit + "Tests/HomeAppKitTests/%sTests.swift" % name for name in ("One", "Two")]
        sources = [kit + "Package.swift", kit + "Sources/HomeAppKit/Replies.swift"]
        app = "ios/HomeApp/Bare.swift"
        root = plant({path: "let x = 1\n" for path in tests + sources + [app]})
        for path, want in [(source, tests) for source in sources] + [(app, [])]:
            with self.subTest(path):
                self.assertEqual(sorted(self.answer(pick(root, path, profile="home"))), want,
                                 "wrong kit suites for " + path)

    def test_py_name_with_no_extension_that_joins_words(self):
        for script in ("tools/run-feed", "tools/run_feed"):
            with self.subTest(script):
                files = {script: "x\n", py("a"): "SH = %r\n" % posixpath.basename(script)}
                self.check(files, script, [py("a")], [], profile="home")

    def test_py_bare_name_that_two_files_bear(self):
        files = dict(two_named("run.sh"), **{py("a"): "NAME = 'run.sh'\n",
                                             py("ok"): "SH = 'addon/homeapp-push/run.sh'\n"})
        # one call asks both: a picker that takes either bearer takes one by set order, which differs per process
        pushed, listed = "addon/homeapp-push/run.sh", "addon/adlist-publish/run.sh"
        got = self.answer(pick(plant(files), pushed, listed, profile="home"))
        self.assertNotIn(py("a"), got, "the picker took a bearer of an ambiguous name")
        self.assertEqual(got, ["== " + pushed, py("ok"), "== " + listed], "wrong suites beside the bare name")

    def test_py_a_folder_name_given_twice_joins_by_the_value_at_each_use(self):
        files = {"app/a.txt": "x\n", "tools/fixtures/b.txt": "x\n", py("a"):
                 "from pathlib import Path\n"
                 "base = Path(__file__).parents[1] / 'app'\nopen(base / 'a.txt')\n"
                 "base = Path(__file__).parent / 'fixtures'\nopen(base / 'b.txt')\n"}
        for path in ("app/a.txt", "tools/fixtures/b.txt"):
            with self.subTest(path):
                self.check(files, path, [py("a")], [], profile="home")

    def test_a_stale_reads_entry_in_a_python_suite(self):
        root = plant({py("a"): "# reads: data/gone.txt\n", "data/d1.txt": "x\n"})
        run = pick(root, "data/d1.txt", profile="home")
        self.assertEqual(run.returncode, 1, "a stale reads: entry did not exit 1:\n" + run.stdout + run.stderr[-2000:])
        self.assertIn("data/gone.txt", run.stderr, "the entry is not named")
        self.assertIn(py("a"), run.stderr, "the suite is not named")

    def test_a_dynamic_python_import_prints_nothing_by_itself(self):
        files = {"tools/mod.py": "leaf = 1\n", py("dyn"): "import importlib\nname = 'm' + 'od'\n"
                 "importlib.import_module(name)\n", py("ok"): "import mod\n"}
        self.check(files, "tools/mod.py", [py("ok")], [], profile="home")

    def test_a_python_file_that_cannot_be_read_says_all(self):
        files = {"tools/base.py": "leaf = 1\n", "tools/mid.py": "import base\n", py("a"): "import mid\n"}
        self.assertEqual(self.answer(pick(plant(files), "tools/base.py", profile="home")), [py("a")],
                         "scope: the readable suite is not picked alone")
        for label, locked in (("suite", py("a")), ("loaded file", "tools/mid.py")):
            with self.subTest(label):
                root = plant(files)
                make_unreadable(os.path.join(root, *locked.split("/")))
                got = self.answer(pick(root, "tools/base.py", profile="home"))
                self.assertEqual(len(got), 1, "want one all: line alone, got %r" % got)
                self.assertTrue(got[0].startswith("all: ") and locked in got[0],
                                "want all: with the file's name, got %r" % got[0])

    def test_no_node_says_all(self):
        root = plant({src("a"): LEAF, suite("a"): imports("a")})
        tools = tempfile.mkdtemp(dir=RUN_FOLDER)
        for name in ("git", "sh"):
            os.symlink(shutil.which(name), os.path.join(tools, name))
        env = dict(ENV, PATH=tools)
        self.assertIsNone(shutil.which("node", path=tools), "scope: node is still on PATH")
        got = self.answer(pick(root, src("a"), env=env))
        self.assertEqual(len(got), 1, "want one all: line alone, got %r" % got)
        self.assertRegex(got[0], r"^all: \S", "want all: with a reason")

    def test_many_paths_answer_as_one_by_one(self):
        root = plant({src("a"): LEAF, src("b"): LEAF, suite("a"): imports("a"), suite("b"): imports("b"),
                      "README.md": "x\n"})
        paths = [src("b"), "README.md", src("a")]
        want = []
        for path in paths:
            want += ["== " + path] + self.answer(pick(root, path))
        self.assertEqual(want, ["== " + src("b"), suite("b"), "== README.md", "== " + src("a"), suite("a")],
                         "scope: the single answers are wrong")
        self.assertEqual(self.answer(pick(root, *paths)), want, "one call answers differently")

    def test_root_is_the_working_folder_when_not_given(self):
        root = plant({src("a"): LEAF, suite("a"): imports("a")})
        self.assertEqual(self.answer(pick(None, src("a"), cwd=root)), [suite("a")])

    def test_a_quote_in_jsx_text_hides_no_name(self):
        for label, word in (("control", "Do not"), ("lone quote", "Don't")):
            with self.subTest(label):
                self.check({src("leaf"): LEAF, "chrome/src/view.jsx": "export const V = () => <p>%s {t('./leaf.js')}</p>;\n"
                            % word, suite("view"): "import '../src/view.jsx';\n"}, src("leaf"), [], [suite("view")])

    def test_a_root_with_nothing_to_pick_from_is_not_an_empty_answer(self):
        root = plant({src("a"): LEAF, suite("a"): imports("a")})
        self.assertEqual(self.answer(pick(root, src("a"))), [suite("a")], "scope: the control repo picks no suite")
        for label, bad in (("missing", os.path.join(root, "no-such-folder")),
                           ("a file", os.path.join(root, *src("a").split("/")))):
            with self.subTest(label):
                run = pick(bad, src("a"))
                self.assertNotEqual(run.returncode, 0, "a --root that is no folder exited 0")
                self.assertIn(bad, run.stderr, "the bad --root is not named")
                self.assertNotIn("Traceback", run.stderr, "a --root that is no folder crashed")
                self.assertEqual(run.stdout, "", "a --root that is no folder still answered")
        with self.subTest("no suite"):
            empty = plant({src("a"): LEAF})
            self.assertEqual(self.answer(pick(empty, src("a"))), ["all: no file matches the tests setting"],
                             "a repo with no suite did not say all:")

    def test_a_js_import_of_a_typescript_file_is_followed(self):
        for ext in ("ts", "tsx"):
            files = {"chrome/src/m.ts": "import './n.js';\n", "chrome/src/n." + ext: LEAF,
                     suite("ts"): "import '../src/m.ts';\n"}
            with self.subTest(ext):
                self.check(files, "chrome/src/n." + ext, [], [suite("ts")])
            with self.subTest("control: n.js is tracked beside n." + ext):
                both = dict(files, **{src("n"): LEAF})
                self.check(both, src("n"), [], [suite("ts")])
                self.check(both, "chrome/src/n." + ext, [], [])

    def test_a_file_that_cannot_be_read_says_all(self):
        files = {src("a"): LEAF, src("mid"): "import './a.js';\n", suite("a"): "import '../src/mid.js';\n"}
        self.assertEqual(self.answer(pick(plant(files), src("a"))), [suite("a")],
                         "scope: the readable suite is not picked alone")
        for label, locked in (("suite", suite("a")), ("loaded file", src("mid"))):
            with self.subTest(label):
                root = plant(files)
                full = os.path.join(root, *locked.split("/"))
                make_unreadable(full)
                with self.assertRaises(OSError, msg="scope: the planted file can still be read"):
                    with open(full, "rb") as handle:
                        handle.read()
                got = self.answer(pick(root, src("a")))
                self.assertEqual(len(got), 1, "want one all: line alone, got %r" % got)
                self.assertTrue(got[0].startswith("all: ") and locked in got[0],
                                "want all: with the file's name, got %r" % got[0])


SETUP = "# setup only: data/list.json; words: drain\n"


def setup_files(suite_text="import helper\n", line=SETUP, **extra):
    """A helper with a `setup only:` line that opens DATA, and one suite of `suite_text`."""
    files = {DATA: "x\n", "tools/helper.py": line + BY_PATH, py("a"): suite_text}
    files.update(extra)
    return files


class SetupLineCase(Answers):
    def pick_home(self, files, path):
        return self.answer(pick(plant(files), path, profile="home"))

    def test_a_setup_only_file_needs_one_of_its_words(self):
        for label, text, want in (("no word", "import helper\n", []),
                                  ("the word", "import helper\nMODE = 'drain'\n", [py("a")])):
            with self.subTest(label):
                self.assertEqual(self.pick_home(setup_files(text), DATA), want, "wrong suites with " + label)

    def test_a_suite_own_naming_of_a_setup_only_file_counts(self):
        files = setup_files("import helper\n" + BY_PATH)
        self.assertEqual(self.pick_home(files, DATA), [py("a")], "the suite's own naming of the file did not count")

    def test_another_way_to_a_setup_only_file_counts(self):
        files = setup_files("import helper\nimport other\n", **{"tools/other.py": BY_PATH})
        self.assertEqual(self.pick_home(files, DATA), [py("a")], "a way past the helper did not count")

    def test_a_reads_line_beats_a_setup_only_line(self):
        files = setup_files("# reads: data/list.json\nimport helper\n")
        self.assertEqual(self.pick_home(files, DATA), [py("a")], "the suite's reads: line did not count")

    def test_a_setup_only_line_changes_only_the_files_it_names(self):
        files = setup_files(**{"tools/helper.py": SETUP + BY_PATH + "open('data/other.json')\n",
                               "data/other.json": "x\n"})
        self.assertEqual(self.pick_home(files, "data/other.json"), [py("a")], "a file the line does not name was left out")

    def test_a_setup_only_line_changes_no_pick_of_a_suite_path(self):
        files = setup_files(line="# setup only: tools/test_b.py; words: drain\n",
                            **{py("b"): "X = 1\n"})
        files["tools/helper.py"] += "B = 'test_b.py'\n"
        self.assertEqual(self.pick_home(files, py("b")), [py("a")], "the line changed the pick of a suite")

    def test_a_setup_only_line_changes_no_pick_of_a_file_with_such_a_line(self):
        files = setup_files(line="# setup only: tools/drain.py; words: drain\n",
                            **{"tools/drain.py": SETUP})
        files["tools/helper.py"] += "import drain\n"
        self.assertEqual(self.pick_home(files, "tools/drain.py"), [py("a")],
                         "the line changed the pick of a file that holds such a line")

    def test_two_lines_of_one_helper_that_name_a_file_both_give_their_words(self):
        lines = SETUP + "# setup only: data/*.json; words: flush\n"
        files = setup_files("import helper\nMODE = 'drain'\n", line=lines, **{py("b"): "import helper\nMODE = 'flush'\n"})
        self.assertEqual(self.pick_home(files, DATA), [py("a"), py("b")], "the words of one line were dropped")

    def test_a_setup_only_line_reads_each_path_and_each_word(self):
        files = setup_files("import helper\nMODE = 'flush'\n",
                            **{"tools/helper.py": "# setup only: data/list.json data/other.json; words: drain, flush\n"
                                                  + BY_PATH + "open('data/other.json')\n",
                               "data/other.json": "x\n", py("b"): "import helper\n"})
        got = self.pick_home(files, "data/other.json")
        self.assertNotIn(py("b"), got, "the line's second path was not read")
        self.assertIn(py("a"), got, "the line's words were not split on commas")

    def test_the_setup_only_line_of_a_suite_leaves_no_suite_out(self):
        files = {DATA: "x\n", py("b"): SETUP + BY_PATH, py("a"): "import test_b\n"}
        self.check(files, DATA, [py("b")], [py("a")], profile="home")

    def test_the_words_of_a_helper_a_suite_does_not_reach_do_not_count(self):
        files = setup_files("import helper\nMODE = 'flush'\n",
                            **{"tools/far.py": "# setup only: data/list.json; words: flush\n" + BY_PATH,
                               py("b"): "import far\n"})
        self.assertNotIn(py("a"), self.pick_home(files, DATA), "a word of an unreached helper counted")

    def test_a_bad_setup_only_line_exits_1_and_names_the_entry(self):
        for label, line, entry in (("stale entry", "# setup only: data/gone.txt; words: drain\n", "data/gone.txt"),
                                   ("no words", "# setup only: data/list.json\n", DATA)):
            with self.subTest(label):
                run = pick(plant(setup_files(line=line)), DATA, profile="home")
                self.assertEqual(run.returncode, 1, "%s did not exit 1:\n%s%s" % (label, run.stdout, run.stderr[-2000:]))
                self.assertIn("setup only: " + entry, run.stderr, "the entry is not named")


class GonePathCase(Answers):
    def test_a_deleted_file_picks_the_suites_that_still_name_it(self):
        files = {suite("a"): imports("gone"), suite("d"): "const f = '../../data/gone.json';\n",
                 src("o"): LEAF, suite("o"): imports("o")}
        for path, want in ((src("gone"), suite("a")), ("data/gone.json", suite("d"))):
            with self.subTest(path):
                self.assertEqual(self.answer(pick(plant(files), path)), [want], "wrong suites for a deleted file")

    def test_a_deleted_python_module_picks_the_suite_that_imports_it(self):
        files = {py("a"): "import gone\n", py("ok"): "X = 1\n"}
        self.assertEqual(self.answer(pick(plant(files), "tools/gone.py", profile="home")), [py("a")],
                         "wrong suites for a deleted module")

    def test_a_deleted_path_changes_no_other_answer_of_the_call(self):
        live, gone = f"{ADDON}/config.yaml", "addon/adlist-publish/config.yaml"
        files = {live: "x\n", py("a"): "NAME = 'config.yaml'\n", py("b"): "P = %r\n" % gone}
        got = self.answer(pick(plant(files), live, gone, py("old"), profile="home"))
        self.assertEqual(got, ["== " + live, py("a"), "== " + gone, py("b"), "== " + py("old")],
                         "a call with deleted and live paths answers wrong")


APP, NEAR = "test/app.test.mjs", "test/near.test.mjs"
WORKER = "worker/w.mjs"
NAMES_WORKER = "import '../worker/w.mjs';\n"


def mailaudit_files(**suites):
    """WORKER and the two suites that the row's `picks` name. `suites` are {app or near: text}."""
    files = {WORKER: LEAF, "test/repo-config.test.mjs": "1;\n", "test/extension-ui.test.mjs": "1;\n"}
    files.update({{"app": APP, "near": NEAR}[name]: text for name, text in suites.items()})
    return files


class LastResortCase(Answers):
    def pick_with(self, files, **keys):
        """The suites for WORKER under a row of its own: no row has two last-resort suites or a `picks` of one."""
        profile = dict(keys, tests=r"^test/[^/]+\.test\.mjs$")
        return sorted(shared_picker.answer(plant(files), profile, [WORKER])[0])

    def test_a_last_resort_suite_is_left_out_when_another_names_the_file(self):
        self.check(mailaudit_files(app=NAMES_WORKER, near=NAMES_WORKER), WORKER, [NEAR], [], profile="mailaudit")

    def test_a_last_resort_suite_that_alone_names_the_file_is_picked(self):
        self.check(mailaudit_files(app=NAMES_WORKER), WORKER, [APP], [], profile="mailaudit")
        got = self.pick_with(mailaudit_files(app=NAMES_WORKER, near=NAMES_WORKER), last_resort=[APP, NEAR])
        self.assertEqual(got, [APP, NEAR], "two last-resort suites dropped each other")

    def test_a_last_resort_suite_stays_when_the_others_only_reach_the_file(self):
        files = dict(mailaudit_files(app=NAMES_WORKER, near="import '../worker/mid.mjs';\n"),
                     **{"worker/mid.mjs": "import './w.mjs';\n"})
        self.check(files, WORKER, [APP], [NEAR], profile="mailaudit")

    def test_a_last_resort_suite_that_declares_the_file_stays(self):
        files = mailaudit_files(app="// reads: worker/w.mjs\n" + NAMES_WORKER, near=NAMES_WORKER)
        self.check(files, WORKER, [APP, NEAR], [], profile="mailaudit")
        got = self.pick_with(mailaudit_files(app=NAMES_WORKER, near=NAMES_WORKER), last_resort=[APP],
                             picks={"worker/": [APP]})
        self.assertEqual(got, [APP, NEAR], "the last-resort drop removed a suite that `picks` gives")

    def test_a_last_resort_name_that_is_no_suite_exits_1(self):
        run = pick(plant(mailaudit_files(near=NAMES_WORKER)), WORKER, profile="mailaudit")
        self.assertEqual(run.returncode, 1, "a stale last_resort name did not exit 1:\n" + run.stdout + run.stderr[-2000:])
        self.assertIn(APP, run.stderr, "the stale name is not named")

RIG = "tools/tests/rig.py"
ONE, TWO, TOP = "data/one.json", "data/two.json", "data/top.json"
# `one` and `two` each read their own file, so the pick shows which of them a suite was given.
READERS = "def one():\n    open('data/one.json')\n\n\ndef two():\n    open('data/two.json')\n\n\n"
USE_ONE = "from tests.rig import one\n"
USE_TWO = "from tests.rig import two\n"
LOADING = "import importlib\n\n\ndef module(name):\n    return importlib.import_module(name)\n\n\n"


def rig_files(more="", head="", **suites):
    """The helper with `one` and `two` between `head` and `more`, the data they read, and `suites` as {name: text}."""
    files = {RIG: head + READERS + more, ONE: "x\n", TWO: "x\n", TOP: "x\n"}
    files.update({py(name): text for name, text in suites.items()})
    return files


class LoaderCallCase(Answers):
    """A function that hands its parameter to an importer names the module that a call of it gives as a literal."""

    MODS = {"tools/mod.py": "leaf = 1\n", "tools/other.py": "leaf = 2\n"}

    def test_a_call_of_a_loader_that_the_suite_defines_names_its_module(self):
        files = dict(self.MODS, **{py("a"): LOADING + "module('mod')\n",
                                   py("b"): "def module(name):\n    return name\n\n\nmodule('mod')\n",
                                   py("c"): LOADING + "module('other')\n"})
        self.check(files, "tools/mod.py", [py("a")], [], profile="home")

    def test_a_call_of_a_loader_from_a_helper_names_its_module(self):
        second = "def second(label, name):\n    return __import__(name)\n"
        for label, text in (("imported by name", "from tests.rig import module\nmodule('mod')\n"),
                            ("under another name", "from tests.rig import module as load\nload('mod')\n"),
                            ("as an attribute", "from tests import rig\nrig.module('mod')\n"),
                            ("__import__ of the second parameter",
                             "from tests.rig import second\nsecond('other', 'mod')\n"),
                            ("through a helper function", "from tests.rig import wrapped\n")):
            with self.subTest(label):
                files = dict(self.MODS, **{RIG: LOADING + second + "\n\ndef wrapped():\n    return module('mod')\n",
                                           py("a"): text, py("c"): "from tests.rig import module\nmodule('other')\n"})
                self.check(files, "tools/mod.py", [], [py("a")], profile="home")

    def test_a_loader_used_past_a_literal_takes_the_helper_whole(self):
        for label, use, want in (("a literal", "module('json')", []),
                                 ("a variable", "module(label)", [py("a")]),
                                 ("the loader passed on", "map(module, label)", [py("a")])):
            with self.subTest(label):
                more = "def pick(label='json'):\n    return %s\n" % use
                files = rig_files(more, head=LOADING, a="from tests.rig import one, pick\n")
                self.assertEqual(self.answer(pick(plant(files), TWO, profile="home")), want,
                                 "wrong suites when a reached definition calls the loader with " + label)


class HelperNamesCase(Answers):
    """A test helper counts for the names a suite uses from it, and whole when the use cannot be followed."""

    def picks(self, files, want, label):
        """`want` is {path: the suite names that must be picked for it}, and no other."""
        root = plant(files)
        for path, names in want.items():
            self.assertEqual(sorted(self.answer(pick(root, path, profile="home"))), [py(n) for n in names],
                             "%s: wrong suites for %s" % (label, path))

    def test_a_suite_is_given_what_the_names_it_uses_read(self):
        for label, one, two in (
                ("from import", USE_ONE, USE_TWO),
                ("from import under another name", "from tests.rig import one as x\nx()\n", USE_TWO),
                ("attribute of the module", "from tests import rig\nrig.one()\n", USE_TWO),
                ("attribute of a dotted import", "import tests.rig\ntests.rig.one()\n", USE_TWO),
                ("attribute of an aliased import", "import tests.rig as r\nr.one()\n", USE_TWO),
                ("import inside a function", "def f():\n    from tests.rig import one\n    one()\n", USE_TWO)):
            with self.subTest(label):
                self.picks(rig_files(a=one, b=two), {ONE: ["a"], TWO: ["b"]}, label)

    def test_a_used_name_brings_what_it_uses_in_turn(self):
        more = "import mod\nPATH = 'data/top.json'\n\n\ndef three():\n    return one(), mod.leaf, open(PATH)\n"
        files = rig_files(more, a="from tests.rig import three\n", b=USE_TWO)
        files["tools/mod.py"] = "leaf = 1\n"
        self.picks(files, {ONE: ["a"], TOP: ["a"], "tools/mod.py": ["a"], TWO: ["b"]}, "a name used by a name")
        # A plant of its own: a base class is named where its child is defined, so every importer is given it.
        more = "class Base:\n    def go(self):\n        two()\n\n\nclass Child(Base):\n    pass\n"
        self.picks(rig_files(more, a="from tests.rig import Child\n"), {TWO: ["a"]}, "a base class")

    def test_a_name_that_another_helper_passes_on_is_followed(self):
        files = rig_files(a="from tests.relay import one\n", b=USE_TWO)
        files["tools/tests/relay.py"] = "from tests.rig import one\n"
        self.picks(files, {ONE: ["a"], TWO: ["b"]}, "a helper's own import of the name")

    def test_a_use_that_cannot_be_followed_takes_the_helper_whole(self):
        mark = "def mark(f):\n    return f\n\n\n"
        for label, text, more, head in (
                ("the module used bare", "from tests import rig\nx = rig\n", "", ""),
                ("getattr on the module", "from tests import rig\ngetattr(rig, 'two')()\n", "", ""),
                ("the module imported and unused", "from tests import rig\n", "", ""),
                ("a star import", "from tests.rig import *\none()\n", "", ""),
                ("a name the helper does not bind", "from tests.rig import one, absent\n", "", ""),
                ("__getattr__", USE_ONE, "def __getattr__(name):\n    return two\n", ""),
                ("a star import in the helper", USE_ONE, "", "from os.path import *\n"),
                ("a decorator the helper defines", USE_ONE, "@mark\ndef three():\n    pass\n", mark),
                ("a decorator the helper binds by another call", USE_ONE, "@needs\ndef three():\n    pass\n",
                 mark + "needs = mark(print)\n"),
                ("a skip name that is bound again", USE_ONE, "@needs\ndef three():\n    pass\n",
                 mark + "import unittest\nneeds = unittest.skip('x')\nneeds = mark\n"),
                ("a decorator on a method", USE_ONE, "class Jobs:\n    @mark\n    def job(self):\n        pass\n", mark),
                ("a metaclass", USE_ONE, "class Job(metaclass=Meta):\n    pass\n", "class Meta(type):\n    pass\n\n\n"),
                ("__init_subclass__", USE_ONE, "class Job(Base):\n    pass\n",
                 "class Base:\n    def __init_subclass__(cls):\n        pass\n\n\n"),
                ("__init_subclass__ of an imported base", USE_ONE, "class Job(Base):\n    pass\n",
                 "from tests.base import Base\n"),
                # Any base but `object`, `TestCase` or a built-in exception can register its subclasses.
                ("a base class of the helper's own", USE_ONE, "class Job(Base):\n    pass\n", "class Base:\n    pass\n\n\n"),
                ("a base passed on by a second helper", USE_ONE, "class Job(Base):\n    pass\n", "from tests.relay import Base\n"),
                ("a base passed on by a package", USE_ONE, "class Job(Base):\n    pass\n", "from tests.pkg import Base\n"),
                ("a dotted base", USE_ONE, "class Job(tests.pkg.Base):\n    pass\n", "import tests.pkg\n"),
                ("a subscripted base", USE_ONE, "class Job(Base[int]):\n    pass\n", "from tests.base import Base\n"),
                ("a product base", USE_ONE, "class Job(app.Plugin):\n    pass\n", "import app\n"),
                ("a walk over subclasses", USE_ONE, "def found():\n    return object.__subclasses__()\n", ""),
                ("a setter that is no property's", USE_ONE, "class Jobs:\n    @Hooks.setter\n    def job(self):\n        pass\n",
                 "class Hooks:\n    @classmethod\n    def setter(cls, f):\n        return f\n\n\n"),
                ("a product decorator", USE_ONE, "@register\ndef job():\n    pass\n", "from app import register\n"),
                ("an atexit decorator", USE_ONE, "@atexit.register\ndef job():\n    pass\n", "import atexit\n"),
                ("an annotation that calls", USE_ONE, "def three(x: mark(print)):\n    pass\n", mark),
                ("a name bound twice", "from tests.rig import parse\n",
                 "def parse():\n    pass\n\n\nfrom tests.marks import mark as parse\n", ""),
                ("a global that a function changes", USE_ONE, "def arm():\n    global HOOK\n    HOOK = two\n",
                 "HOOK = None\n"),
                ("a value that a function mutates", USE_ONE, "def arm():\n    REG.append(two)\n", "REG = []\n"),
                ("a decorator another helper defines", USE_ONE, "@mark\ndef three():\n    pass\n",
                 "from tests.marks import mark\n"),
                ("globals()", "from tests.rig import find\n", "def find():\n    return globals()['two']\n", ""),
                ("an import by a variable", "from tests.rig import find\n",
                 "def find(n='x'):\n    return __import__(n + 'y')\n", "")):
            with self.subTest(label):
                files = rig_files(more, head, a=text)
                files["tools/tests/marks.py"] = mark
                files["tools/tests/base.py"] = "class Base:\n    def __init_subclass__(cls):\n        pass\n"
                files["tools/tests/relay.py"] = "from tests.base import Base\n"
                files["tools/tests/pkg/__init__.py"] = "from tests.pkg.base import Base\n"
                files["tools/tests/pkg/base.py"] = files["tools/tests/base.py"]
                files["tools/app.py"] = "def register(f):\n    return f\n\n\nclass Plugin:\n    pass\n"
                self.picks(files, {TWO: ["a"]}, label)

    def test_what_runs_when_a_helper_is_imported_always_counts(self):
        read = "open('data/top.json')"
        # A bare call or a block can run or register what no used name shows, so it takes the helper whole and `two`
        # counts too. The other shapes are plain, and the helper is still read by name.
        for label, more in (("a call", read + "\n"),
                            ("an assigned call", "X = %s\n" % read),
                            ("a block", "if True:\n    X = %s\n" % read),
                            ("a try block", "try:\n    X = %s\nexcept OSError:\n    pass\n" % read),
                            ("a default argument", "def three(x=%s):\n    pass\n" % read),
                            ("a class body", "class Three:\n    x = %s\n" % read),
                            ("a decorator of the standard library",
                             "import os\nimport unittest\nFLAG = 'data/top.json'\n\n\n"
                             "@unittest.skipUnless(os.path.exists(FLAG), 'x')\nclass Three:\n    pass\n")):
            with self.subTest(label):
                two = ["a"] if label in ("a call", "a block", "a try block") else []
                self.picks(rig_files(more, a=USE_ONE), {TOP: ["a"], TWO: two}, label)

    def test_a_helper_that_a_helper_imports_runs_its_top_level(self):
        files = rig_files(head="from tests import far\n", a=USE_ONE)
        files["tools/tests/far.py"] = "open('data/top.json')\n\n\ndef f():\n    open('data/two.json')\n"
        self.picks(files, {TOP: ["a"]}, "the far helper's top level")

    def test_a_skip_condition_from_a_helper_is_picked(self):
        cond = "import os\nimport unittest\nFLAG = 'data/top.json'\n"
        for label, more, text in (
                ("a decorator the helper binds", "needs = unittest.skipUnless(os.path.exists(FLAG), 'x')\n",
                 "from tests.rig import needs\n\n\n@needs\nclass T:\n    pass\n"),
                ("a condition name", "",
                 "import unittest\nfrom tests.rig import FLAG\n\n\n@unittest.skipUnless(FLAG, 'x')\n"
                 "class T:\n    pass\n")):
            with self.subTest(label):
                self.picks(rig_files(more, cond, a=text), {TOP: ["a"], TWO: []}, label)

    def test_a_helper_that_applies_a_skip_condition_still_reads_by_name(self):
        # A skip condition registers nothing, so it hides no name of the helper that applies it.
        use = "@needs\nclass Three:\n    pass\n"
        for label, call in (("skip", "skip('x')"), ("skipIf", "skipIf(False, 'x')"),
                            ("skipUnless", "skipUnless(True, 'x')")):
            bound = "import unittest\nneeds = unittest.%s\n" % call
            for home, head in (("its own", bound), ("another helper's", "from tests.marks import needs\n")):
                with self.subTest(label, home=home):
                    files = rig_files(use, head, a=USE_ONE)
                    files["tools/tests/marks.py"] = bound
                    self.picks(files, {ONE: ["a"], TWO: []}, "%s, %s" % (label, home))

    def test_a_decorator_that_registers_nothing_keeps_the_helper_read_by_name(self):
        method = "class Three:\n    @%s\n    def go(cls):\n        pass\n"
        function = "@%s\ndef three():\n    pass\n"
        for label, head, more in (
                ("staticmethod", "", method % "staticmethod"),
                ("classmethod", "", method % "classmethod"),
                ("property", "", method % "property"),
                ("functools", "import functools\n", function % "functools.lru_cache(None)"),
                ("contextmanager", "import contextlib\n", function % "contextlib.contextmanager"),
                ("dataclass", "from dataclasses import dataclass\n", "@dataclass\nclass Three:\n    x: int = 0\n"),
                ("skip on a method", "import unittest\n", method % "unittest.skip('x')"),
                ("mock.patch", "from unittest import mock\n", function % "mock.patch('os.sep', '/')"),
                ("no base", "", "class Three:\n    pass\n"),
                ("object", "", "class Three(object):\n    pass\n"),
                ("unittest.TestCase", "import unittest\n", "class Three(unittest.TestCase):\n    pass\n"),
                ("TestCase", "from unittest import TestCase\n", "class Three(TestCase):\n    pass\n"),
                ("a built-in exception", "", "class Three(ValueError):\n    pass\n"),
                ("a property's setter", "", method % "property" + "\n    @go.setter\n    def go(self, x):\n        pass\n")):
            with self.subTest(label):
                self.picks(rig_files(more, head, a=USE_ONE), {ONE: ["a"], TWO: []}, label)

    def test_the_module_fixtures_of_a_helper_count_though_no_name_reads_them(self):
        # unittest runs them for a test class that a suite borrows. A function of any other name is the control.
        for name, want in (("setUpModule", ["a"]), ("tearDownModule", ["a"]), ("unused", [])):
            with self.subTest(name):
                files = rig_files("def %s():\n    mod.start()\n" % name, "import mod\n", a=USE_ONE)
                files["tools/mod.py"] = "leaf = 1\n"
                self.picks(files, {"tools/mod.py": want}, name)
        prep = "import mod\n\n\ndef start():\n    mod.start()\n\n\nsetUpModule = start\n"
        for label, head, more in (
                ("setUpModule assigned", "import mod\n", "def _prep():\n    mod.start()\n\n\nsetUpModule = _prep\n"),
                ("tearDownModule assigned", "import mod\n",
                 "def _prep():\n    mod.stop()\n\n\ntearDownModule = _prep\n"),
                ("setUpModule imported", "from tests.prep import setUpModule\n", ""),
                ("imported under the name", "from tests.prep import start as setUpModule\n", "")):
            with self.subTest(label):
                files = rig_files(more, head, a=USE_ONE)
                files.update({"tools/mod.py": "leaf = 1\n", "tools/tests/prep.py": prep})
                self.picks(files, {"tools/mod.py": ["a"]}, label)

    def test_a_suite_that_a_suite_imports_is_given_only_the_names_used(self):
        for label, text in (("from import", "from test_a import one\n"),
                            ("attribute of the module", "import test_a\ntest_a.one()\n")):
            with self.subTest(label):
                files = rig_files(a=READERS, b=text)
                self.picks(files, {ONE: ["a", "b"], TWO: ["a"]}, label)


def table_case(row, profile):
    return lambda self: self.check(*row, profile=profile)


for _table, _profile in ((TABLE, "ios_adblock"), (PY_TABLE, "home")):
    for _name, _row in _table.items():
        setattr(PickCase, "test_" + _name, table_case(_row, _profile))


if __name__ == "__main__":
    unittest.main()
