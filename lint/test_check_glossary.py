#!/usr/bin/env python3
"""Cases for lint/check_glossary.py. Standard library only.

    python3 lint/test_check_glossary.py

GLOSSARY.md holds one table under `## Terms`: term, meaning, home, not. The check fails when a
row's home is not an existing file or a rule marker, when a file the change adds has a path
segment that a row lists under "not", and when a line the change adds holds a "not" name in an
identifier, a rule anchor, a record slug or a hook message, and when a line it adds holds one in a guard case
name or a comment of a code file. It never reads docstrings or Markdown. A name that a row
keeps passes: the row's meaning holds the backticked name, then ` stays`, as the review log row does
for its slug.

Each case builds a temp tree: a copy of the module, the rule-audit module it reads rule markers
from, and the files it checks. The diff cases also make a temp git repo and set
refs/remotes/origin/main, the base the script diffs against. GLOSSARY_UNDER_TEST overrides the
module path.
"""
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
MODULE = os.environ.get("GLOSSARY_UNDER_TEST") or os.path.join(HERE, "check_glossary.py")
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
import tracked_tree  # noqa: E402  copies what git lists, so no fixture lists files (testing/tracked_tree.py)
from hook_catalog import CONCEPT_BEGIN, CONCEPT_END, CONCEPTS_DIR, concept_block_span, is_concept_page  # noqa: E402  the one home of a concept page's markers, folder and block

CLAUDE_MD = "# Rules\n\nOne rule.<!-- rule:one-rule -->\n"
HEAD = "# Glossary\n\n## Terms\n\n| Term | Meaning | Home | Not |\n|---|---|---|---|\n"
ROWS = ("| handoff | A session's notes file. | `docs/handoff.md` | `handover` |\n"
        "| batch | Lane PRs that merge together. | `rule:one-rule` | `batch branch`, `bundle` |\n"
        "| owner | The person who rules. | `rule:one-rule` | — |\n")


class Fixture(unittest.TestCase):
    def setUp(self):
        self.assertTrue(os.path.isfile(MODULE), "module absent: lint/check_glossary.py")
        self.tree = tempfile.mkdtemp(prefix="gls_")
        self.addCleanup(tracked_tree.rm_tree, self.tree)
        tracked_tree.copy_tracked(self.tree, "lint", "hooks")  # rule_audit.py and the check's other imports
        shutil.copyfile(MODULE, os.path.join(self.tree, "lint", "check_glossary.py"))
        self.put("CLAUDE.md", CLAUDE_MD)
        self.put("docs/handoff.md", "# Handoff\n")
        self.put("GLOSSARY.md", HEAD + ROWS)
        self.symlinks_made = False

    def put(self, rel, text="x\n"):
        path = os.path.join(self.tree, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)

    def run_check(self, *args, ci=False):
        env = {k: v for k, v in os.environ.items() if k != "CI"}
        if ci:
            env["CI"] = "true"
        r = subprocess.run([sys.executable, os.path.join(self.tree, "lint", "check_glossary.py"), *args],
                           cwd=self.tree, capture_output=True, encoding="utf-8", env=env)
        return r.returncode, r.stdout + r.stderr

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.tree, check=True, capture_output=True, encoding="utf-8").stdout

    def make_symlink(self, target, rel):
        """A symlink at rel. git on Windows defaults core.symlinks to false, which stores it as a plain file, so the repo turns it on."""
        try:
            os.symlink(target, os.path.join(self.tree, *rel.split("/")))
        except (OSError, NotImplementedError):
            self.skipTest("the file system refuses symlinks")
        self.symlinks_made = True
        if os.path.isdir(os.path.join(self.tree, ".git")):
            self.git("config", "core.symlinks", "true")

    def base_repo(self):
        """Commit the tree as origin/main, then return; later puts are the change."""
        self.git("init", "-q")
        if self.symlinks_made:
            self.git("config", "core.symlinks", "true")
        self.git("-c", "user.email=t@t", "-c", "user.name=t", "add", "-A")
        self.git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "base")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")

    def commit(self):
        self.git("-c", "user.email=t@t", "-c", "user.name=t", "add", "-A")
        self.git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "change")

    def change(self, rel, text):
        """Commit the fixture as the base once, then add one file as the change. Each call reads only that file's diff."""
        if not os.path.isdir(os.path.join(self.tree, ".git")):
            self.base_repo()
        else:
            self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.put(rel, text)
        self.commit()
        return self.run_check()


class GlossaryTests(Fixture):
    # Homes

    def test_clean_tree_passes(self):
        code, out = self.run_check("docs/notes.md")
        self.assertEqual(code, 0, out)

    def test_missing_home_path_fails(self):
        self.put("GLOSSARY.md", HEAD + ROWS + "| debt | A gap. | `debts/README.md` | — |\n")
        code, out = self.run_check("docs/notes.md")
        self.assertEqual(code, 1, out)
        self.assertIn("debts/README.md", out)

    def test_missing_rule_home_fails(self):
        self.put("GLOSSARY.md", HEAD + ROWS + "| note | A line. | `rule:no-such-rule` | — |\n")
        code, out = self.run_check("docs/notes.md")
        self.assertEqual(code, 1, out)
        self.assertIn("rule:no-such-rule", out)

    def test_row_with_no_home_fails(self):
        self.put("GLOSSARY.md", HEAD + ROWS + "| note | A line. |  | — |\n")
        code, out = self.run_check("docs/notes.md")
        self.assertEqual(code, 1, out)
        self.assertIn("note", out)

    def test_not_tag_other_than_this_sense_is_reported(self):
        self.put("GLOSSARY.md", HEAD + ROWS + "| finding | A report. | `rule:one-rule` | `issue (prose)` |\n")
        code, out = self.run_check("docs/notes.md")
        self.assertEqual(code, 1, out)
        self.assertIn("finding", out)
        self.assertIn("(prose)", out)

    def test_missing_glossary_fails(self):
        os.remove(os.path.join(self.tree, "GLOSSARY.md"))
        code, out = self.run_check("docs/notes.md")
        self.assertEqual(code, 1, out)

    def test_glossary_with_no_rows_fails(self):
        self.put("GLOSSARY.md", HEAD)
        code, out = self.run_check("docs/notes.md")
        self.assertEqual(code, 1, out)

    def test_rows_outside_terms_section_are_not_read(self):
        self.put("GLOSSARY.md", HEAD + ROWS + "\n## Open\n\n| step | Two meanings. | `nowhere.md` | — |\n")
        code, out = self.run_check("docs/notes.md")
        self.assertEqual(code, 0, out)

    # Not-names in paths, files given

    def test_given_path_with_not_name_fails(self):
        code, out = self.run_check("hooks/handover_note.py")
        self.assertEqual(code, 1, out)
        self.assertIn("handover", out)
        self.assertIn("handoff", out)

    def test_multi_word_not_name_in_hyphen_segment_fails(self):
        code, out = self.run_check("docs/batch-branch-notes.md")
        self.assertEqual(code, 1, out)
        self.assertIn("batch branch", out)

    def test_not_name_ignores_case(self):
        code, out = self.run_check("docs/HandOver.md")
        self.assertEqual(code, 1, out)

    def test_not_name_inside_a_longer_word_passes(self):
        code, out = self.run_check("docs/rebundled.md", "docs/handoverly.md")
        self.assertEqual(code, 0, out)

    def test_plural_not_name_fails(self):
        code, out = self.run_check("docs/handovers.md")
        self.assertEqual(code, 1, out)
        code, out = self.run_check("docs/batch-branches.md")
        self.assertEqual(code, 1, out)

    def test_camel_case_not_name_fails(self):
        code, out = self.run_check("hooks/batchBranch.py")
        self.assertEqual(code, 1, out)
        code, out = self.run_check("hooks/HandoverNote.py")
        self.assertEqual(code, 1, out)

    def test_multi_word_split_across_segments_passes(self):
        code, out = self.run_check("batch/branch.md")
        self.assertEqual(code, 0, out)

    def test_dash_means_no_not_name(self):
        code, out = self.run_check("docs/x.md")
        self.assertEqual(code, 0, out)

    # Not-names in paths, from the diff

    def test_added_path_with_not_name_fails(self):
        self.base_repo()
        self.put("hooks/bundle.py")
        self.commit()
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("hooks/bundle.py", out)

    def test_prose_mention_of_not_name_passes(self):
        self.base_repo()
        self.put("docs/readme.md", "Never call a handoff a handover, or a batch a bundle.\n")
        self.commit()
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_old_path_with_not_name_passes(self):
        self.put("docs/handover.md")
        self.base_repo()
        self.put("docs/handover.md", "changed\n")
        self.commit()
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_renamed_path_with_not_name_fails(self):
        self.put("docs/old.md", "same text\n" * 20)
        self.base_repo()
        self.git("mv", "docs/old.md", "docs/handover.md")
        self.commit()
        code, out = self.run_check()
        self.assertEqual(code, 1, out)

    def test_clean_diff_passes(self):
        self.base_repo()
        self.put("docs/handoff-notes.md")
        self.commit()
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_unreadable_diff_is_red_in_ci(self):
        # No git repo: the diff cannot run. Unknown is red in CI and quiet locally.
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertIn("UNKNOWN", out)
        env = dict(os.environ, CI="true")
        r = subprocess.run([sys.executable, os.path.join(self.tree, "lint", "check_glossary.py")],
                           cwd=self.tree, capture_output=True, encoding="utf-8", env=env)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_unknown_option_fails(self):
        code, out = self.run_check("--files")
        self.assertEqual(code, 1, out)


class CodeNameTests(Fixture):
    """The widened check: identifiers, rule anchors, record slugs and hook messages on added lines."""
    # "sub" "agent" is split: the whole-tree retired-names scan reads this file, and must not read the name here.
    EXTRA = ("| refuse | What a guard does. | `rule:one-rule` | `deny (this sense)`, `block (this sense)` |\n"
             "| agent | Anything the Agent tool starts. | `rule:one-rule` | `sub" "agent` |\n"
             "| safety hole | A guard that lets an act through. | `rule:one-rule` | `hole` |\n"
             "| helper | A worker that runs one task. | `rule:one-rule` | `worker (this sense)` |\n"
             "| record | One entry in a records folder. | `rule:one-rule` | `entry (this sense)` |\n")

    def setUp(self):
        super().setUp()
        self.put("GLOSSARY.md", HEAD + ROWS + self.EXTRA)

    def red(self, rel, text, *shown):
        code, out = self.change(rel, text)
        self.assertEqual(code, 1, out)
        for s in shown:
            self.assertIn(s, out)

    def green(self, rel, text):
        code, out = self.change(rel, text)
        self.assertEqual(code, 0, out)

    # Identifiers

    def test_python_identifier_with_not_name_fails(self):
        self.red("hooks/x.py", "def bundle_it():\n    pass\n", "hooks/x.py:1", "bundle")

    def test_python_camel_and_attribute_and_argument_fail(self):
        self.red("hooks/x.py", "def f(batchBranch):\n    pass\n", "batch branch")
        self.red("hooks/y.py", "import os\nos.bundle = 1\n", "hooks/y.py:2")
        self.red("hooks/z.py", "def f(*, bundle=1):\n    pass\n", "hooks/z.py:1")

    def test_javascript_identifier_fails(self):
        self.red("actions/x.mjs", "const handover = 1;\n", "actions/x.mjs:1")

    def test_shell_and_yaml_identifier_fail(self):
        self.red("bin/x.sh", "bundle=1\n", "bin/x.sh:1")
        self.red(".github/workflows/x.yml", "jobs:\n  bundle:\n    runs-on: x\n", "x.yml:2")

    def test_clean_identifier_passes(self):
        self.green("hooks/x.py", "def handoff_note():\n    pass\n")

    def test_not_name_inside_a_longer_identifier_word_passes(self):
        self.green("hooks/x.py", "def bundled_up():\n    pass\n")

    def test_docstring_prose_passes(self):
        self.green("hooks/x.py", '"""The handover is prose."""\nx = 1\n')

    def test_platform_names_pass_and_compounds_fail(self):
        self.green("hooks/x.py", 'subagent_type = "subagent_type"\nSubagentStop = 1\n')
        self.green("hooks/y.py", 'import os\nos.environ["CLAUDE_CODE_SUBAGENT_MODEL"] = "x"\n')
        self.red("hooks/z.py", "sub" "agent_count = 1\n", "hooks/z.py:1")

    def test_a_name_that_is_an_existing_file_path_passes(self):
        # Tracked before the change, so the change adds only the line that names it.
        self.put("docs/handover/notes.md", "# Notes\n")
        self.green("hooks/x.py", 'NOTES = "docs/handover/notes.md"\n')
        self.green("lint/x.json", '{"docs/handover/notes.md": {"kind": "check"}}\n')

    def test_a_name_with_no_such_file_is_still_a_finding(self):
        self.red("hooks/x.py", 'NOTES = "docs/handover/none.md"\n', "hooks/x.py:1")
        self.red("lint/x.json", '{"docs/handover/none.md": {"kind": "check"}}\n', "lint/x.json:1")

    def test_this_sense_word_is_left_out_of_code_names(self):
        self.green("hooks/x.py", 'deny = 1\nblock_it = 2\nMSG = "The guard will deny it."\n')
        self.green("actions/x.mjs", "const renderBlock = 1;\n")

    def test_this_sense_word_fails_in_a_path_and_passes_in_code_beside_it(self):
        """One added file holds a "(this sense)" word in its path, an identifier, a string and a hook message.
        Only the path fails. A path, anchor or slug is a name a reader copies, so the check reads it there.
        Code can use the word in its other sense, so the check leaves the identifier, string and message to a reviewer."""
        code, out = self.change("hooks/worker_slot.py",
                                'worker_slot = 1\nKEY = "worker_slot"\nMSG = "The worker slot is free."\n')
        self.assertEqual(code, 1, out)
        self.assertIn("hooks/worker_slot.py", out)
        for line in (1, 2, 3):
            self.assertNotIn("hooks/worker_slot.py:%d" % line, out)

    def test_this_sense_words_are_never_read_as_the_name(self):
        """The tag's own words, "this sense", are never read: not in a path, anchor, slug, identifier or message."""
        self.put("GLOSSARY.md", HEAD + ROWS + self.EXTRA
                 + "| finding | A report. | `rule:one-rule` | `issue (this sense)` |\n")
        self.base_repo()
        self.put("docs/this-sense-notes.md", "Sync: `this-sense-log` <!-- rule:this-sense-rule -->\n")
        self.put("hooks/x.py", 'issue_this_sense = 1\nthis_sense = 2\nMSG = "Refused: an issue this sense."\n')
        self.commit()
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_this_sense_name_fails_in_a_path_an_anchor_and_a_slug(self):
        """A "(this sense)" name is read where a reader copies a name: a new path, a rule anchor and a backticked slug."""
        self.red("hooks/worker_slot.py", "x = 1\n", "hooks/worker_slot.py")
        self.red("CLAUDE.md", CLAUDE_MD + "Two.<!-- rule:roles-worker-slot -->\n", "CLAUDE.md:4")
        self.red("docs/notes.md", "See `write-the-entry-slug-now`.\n", "docs/notes.md:1")

    def test_issues_key_passes_in_yaml_only(self):
        self.put("GLOSSARY.md", HEAD + ROWS + "| finding | A report. | `rule:one-rule` | `issue` |\n")
        self.green(".github/workflows/x.yml", "permissions:\n  issues: write\n")

    def test_only_added_lines_are_read(self):
        self.put("hooks/x.py", "def bundle_old():\n    pass\n")
        self.base_repo()
        self.put("hooks/x.py", "def bundle_old():\n    pass\n\n\ndef fine():\n    pass\n")
        self.commit()
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_a_changed_line_is_read(self):
        self.put("hooks/x.py", "def bundle_old():\n    pass\n")
        self.base_repo()
        self.put("hooks/x.py", "def bundle_old(a):\n    pass\n")
        self.commit()
        code, out = self.run_check()
        self.assertEqual(code, 1, out)

    def test_marked_line_passes(self):
        self.green("hooks/x.py", "bundle = 1  # glossary-ok: the platform spells it so\n")

    def test_given_file_is_read_whole(self):
        self.put("hooks/x.py", "bundle = 1\n")
        code, out = self.run_check("hooks/x.py")
        self.assertEqual(code, 1, out)

    def test_unparsable_python_is_unknown_and_red_in_ci(self):
        self.put("hooks/x.py", "def (:\n")
        code, out = self.run_check("hooks/x.py")
        self.assertEqual(code, 0, out)
        self.assertIn("UNKNOWN", out)
        r = subprocess.run([sys.executable, os.path.join(self.tree, "lint", "check_glossary.py"), "hooks/x.py"],
                           cwd=self.tree, capture_output=True, encoding="utf-8", env=dict(os.environ, CI="true"))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    # Rule anchors and record slugs

    def test_anchor_with_not_name_fails(self):
        self.red("CLAUDE.md", CLAUDE_MD + "Two.<!-- rule:one-bundle-rule -->\n", "CLAUDE.md:4", "bundle")

    def test_anchor_reference_in_code_comment_fails(self):
        self.red("hooks/x.py", "x = 1  # rule:one-bundle-rule\n", "hooks/x.py:1")

    def test_clean_anchor_passes(self):
        self.green("CLAUDE.md", CLAUDE_MD + "Two.<!-- rule:two-lanes-merge -->\n")

    def test_backticked_slug_in_markdown_fails(self):
        self.red("docs/notes.md", "See `handover-notes-record` for why.\n", "docs/notes.md:1", "handover")
        # A slug that `recorded` names cites a record, so it is not read. The same slug it does not name still is.
        spec = importlib.util.spec_from_file_location("glossary_under_test", MODULE)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        table = module.rows(HEAD + ROWS)
        for known, found in (({"handover-notes-record"}, 0), (set(), 1)):
            with self.subTest(recorded=known):
                problems = module.code_problems("docs/notes.md", "See `handover-notes-record` for why.\n", table,
                                                recorded=known.__contains__)
                self.assertEqual(len(problems), found, problems)

    def test_slug_key_in_json_fails(self):
        self.red("lint/x.json", '{"bundle-it-now": {"kind": "check"}}\n', "lint/x.json:1")

    def test_unticked_hyphen_prose_passes(self):
        self.green("docs/notes.md", "A bundle-of-lanes phrase, and a handover-style note.\n")

    # Hook messages

    def test_hook_message_with_not_name_fails(self):
        self.red("hooks/guard.py", 'MSG = "Refused: this handover is stale."\n', "hooks/guard.py:1", "handover")

    def test_hook_pattern_string_passes(self):
        self.green("hooks/guard.py", 'PAT = r"(?im)^[ \\t]*(bundle|round)[ \\t]+(\\d)"\n')

    def test_hook_message_f_string_fails(self):
        self.red("hooks/guard.py", 'def m(x):\n    return f"Refused {x}: a bundle."\n', "hooks/guard.py:2")

    def test_clean_hook_message_passes(self):
        self.green("hooks/guard.py", 'MSG = "Refused: this handoff is stale."\n')

    def test_test_fixture_message_passes(self):
        self.green("hooks/test_guard.py", 'MSG = "Refused: this handover is stale."\n')

    def test_mutation_test_snippet_passes(self):
        self.green("hooks/mutate_guard.py", 'M = "return bundle(x)  # a bundle"\n')

    def test_message_outside_hooks_passes(self):
        self.green("lint/x.py", 'MSG = "a handover line"\n')

    def test_hook_docstring_passes(self):
        self.green("hooks/guard.py", 'def f():\n    """The handover case."""\n')

    # Scanner traps (rule building-scanner-respects-strings)

    def test_slashes_in_a_string_do_not_open_a_comment(self):
        self.red("actions/x.mjs", 'const u = "http://x"; const bundle = 1;\n', "actions/x.mjs:1")

    def test_block_comment_opener_in_a_string_does_not_open_a_comment(self):
        self.red("actions/x.mjs", 'const a = "/*"; const bundle = 2; /* end */\n', "actions/x.mjs:1")

    def test_hash_in_a_shell_string_does_not_open_a_comment(self):
        self.red("bin/x.sh", 'echo "# x"; bundle=1\n', "bin/x.sh:1")

    def test_python_hash_in_a_string_does_not_hide_the_line(self):
        self.red("hooks/x.py", 'a = "# x"; bundle = 1\n', "hooks/x.py:1")

    def test_template_literal_spans_lines(self):
        text = "const t = `a // b\n a handover /* c\n`;\nconst bundle = 1;\n"
        self.red("actions/x.mjs", text, "actions/x.mjs:4")
        self.green("actions/y.mjs", "const t = `a // b\n a handover /* c\n`;\nconst fine = 1;\n")

    def test_lone_quote_in_a_comment_does_not_swallow_the_next_line(self):
        self.red("actions/x.mjs", "// don't use it\nconst bundle = 1;\n", "actions/x.mjs:2")
        self.red("bin/x.sh", "# don't use it\nbundle=1\n", "bin/x.sh:2")
        self.red("hooks/x.py", "# don't use it\nbundle = 1\n", "hooks/x.py:2")

    def test_lone_quote_in_jsx_text_does_not_swallow_the_next_line(self):
        self.red("actions/x.mjs", "const p = <p>Don't</p>;\nconst bundle = 1;\n", "actions/x.mjs:2")

    def test_lone_quote_in_shell_text_does_not_swallow_the_next_line(self):
        self.red("bin/x.sh", "echo don't\nbundle=1\n", "bin/x.sh:2")


    # False alarms and misses that a scanner built from one regex per language would have

    def test_a_term_that_holds_a_not_word_passes(self):
        self.green("hooks/x.py", "safety_hole = 1\nclass SafetyHole:\n    pass\nM = 'This is a safety hole.'\n")
        self.green("CLAUDE.md", CLAUDE_MD + "Two.<!-- rule:roles-safety-hole-check -->\n")
        self.green("docs/notes.md", "See `no-safety-hole-opened`.\n")

    def test_the_bare_not_word_still_fails_beside_a_term(self):
        self.red("hooks/x.py", "hole = 1\nsafety_hole = 2\n", "hooks/x.py:1")

    def test_a_regex_literal_with_a_backtick_does_not_flip_the_string_parity(self):
        self.red("actions/x.mjs", "const a = s.replace(/[()`]/g, '');\nconst b = `t`;\nconst bundle = 1;\n", "actions/x.mjs:3")

    def test_a_regex_literal_with_a_quote_does_not_hide_the_line(self):
        self.red("actions/x.mjs", 'const a = s.replace(/"/g, ""); const bundle = 1;\n', "actions/x.mjs:1")

    def test_a_division_is_not_a_regex(self):
        self.red("actions/x.mjs", "const a = b / c; const bundle = d / e;\n", "actions/x.mjs:1")

    def test_powershell_backtick_is_an_escape_not_a_string(self):
        self.red("bin/x.ps1", 'Write-Host "a`"b"; $bundle = 1\nWrite-Host `\n$bundle2 = 2\n', "bin/x.ps1:1")

    def test_shell_hash_inside_a_word_is_not_a_comment(self):
        self.red("bin/x.sh", 'n=${#x}; bundle=1\n', "bin/x.sh:1")
        self.red("bin/y.sh", 'echo $#; bundle=1\n', "bin/y.sh:1")

    def test_shell_heredoc_body_is_prose(self):
        self.green("bin/x.sh", "cat <<EOF\nthe handover note\nEOF\nfine=1\n")
        self.red("bin/y.sh", "cat <<'EOF'\nthe note\nEOF\nbundle=1\n", "bin/y.sh:4")

    def test_unquoted_yaml_prose_passes_and_keys_and_names_fail(self):
        self.green("actions/x.yml", "description: Fails on a bundle in the lane.\nruns:\n  using: composite\n")
        self.red("actions/y.yml", "needs: bundle\n", "actions/y.yml:1")
        self.red("actions/z.yml", "steps:\n  - bundle\n", "actions/z.yml:2")
        self.green("actions/w.yml", "steps:\n  - run: |\n      echo a handover here\n      echo b\n")

    def test_an_f_string_message_is_read_whole(self):
        self.red("hooks/guard.py", 'def m(a, n):\n    return f"{a} handover {n}"\n', "hooks/guard.py:2")

    def test_a_message_with_one_word_and_punctuation_fails(self):
        self.red("hooks/guard.py", 'A = "handover:"\nB = "(handover)"\n', "hooks/guard.py:1")

    def test_a_multi_line_message_is_read_when_any_of_its_lines_is_added(self):
        self.red("hooks/guard.py", 'M = ("first line "\n     "then a handover line")\n', "hooks/guard.py")
        self.red("hooks/y.py", 'M = """first\nthe handover\n"""\n', "hooks/y.py")

    def test_more_extensions_are_read(self):
        for ext in (".ts", ".tsx", ".jsx", ".bash", ".toml"):
            self.red("src/x" + ext, "bundle = 1\n", "src/x" + ext)

    def test_a_from_import_module_is_read(self):
        self.red("hooks/x.py", "from handover import f\n", "hooks/x.py:1")

    def test_a_non_utf8_or_odd_named_file_is_no_traceback(self):
        self.base_repo()
        with open(os.path.join(self.tree, "hooks", "bad.py"), "wb") as f:
            f.write(b"x = '\xff'\n")
        self.put("docs/\u00e4.md", "fine\n")
        self.commit()
        code, out = self.run_check()
        self.assertNotIn("Traceback", out)
        self.assertEqual(code, 0, out)

    # Plural terms, diff headers and more script forms

    def test_a_plural_term_that_holds_a_not_word_passes(self):
        self.green("hooks/x.py", "safety_holes = 1\n")
        self.green("docs/notes.md", "See `safety-holes-closed`.\n")
        self.green("CLAUDE.md", CLAUDE_MD + "Two.<!-- rule:safety-holes-closed -->\n")
        self.green("hooks/y.py", "safety_hole = 1\nclass SafetyHole:\n    pass\n")
        self.green("docs/more.md", "See `safety-hole-closed`.\n")
        self.red("hooks/z.py", "holes = 1\n", "hooks/z.py:1")

    def test_a_changed_file_with_a_space_in_its_name_is_read(self):
        self.red("hooks/a b.py", "bundle = 1\n", "hooks/a b.py:1")

    def test_a_repo_with_no_diff_prefix_is_read(self):
        self.base_repo()
        self.git("config", "diff.noprefix", "true")
        self.put("hooks/x.py", "bundle = 1\n")
        self.commit()
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("hooks/x.py:1", out)

    def test_a_repo_with_mnemonic_diff_prefix_is_read(self):
        # Guards against a regression: git ignores this setting for a diff between two commits.
        self.base_repo()
        self.git("config", "diff.mnemonicPrefix", "true")
        self.put("hooks/x.py", "bundle = 1\n")
        self.commit()
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("hooks/x.py:1", out)

    def test_an_added_line_that_starts_with_two_pluses_is_not_a_header(self):
        code, out = self.change("docs/notes.md", "++ x\n")
        self.assertEqual(code, 0, out)
        self.assertNotIn("UNKNOWN", out)
        # The row `+++ x` must not end the file's later hunk: the second hunk holds the name.
        self.change("bin/x.sh", "one\ntwo\nthree\nfour\nfive\n")
        code, out = self.change("bin/x.sh", "++ x\ntwo\nthree\nfour\nbundle=1\n")
        self.assertEqual(code, 1, out)
        self.assertIn("bin/x.sh:5", out)
        self.assertNotIn("UNKNOWN", out)

    def test_a_diff_header_with_no_readable_path_is_unknown_and_red_in_ci(self):
        # git quotes a file name that is not UTF-8 as octal escapes, so the header names no path.
        # The case skips where the file system refuses such a name (Windows, macOS).
        self.base_repo()
        os.makedirs(os.path.join(self.tree, "hooks"), exist_ok=True)
        try:
            with open(os.path.join(os.fsencode(self.tree), b"hooks", b"\xff.py"), "wb") as f:
                f.write(b"bundle = 1\n")
        except (OSError, ValueError):
            self.skipTest("the file system refuses a name that is not UTF-8")
        self.commit()
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertIn("UNKNOWN", out)
        code, out = self.run_check(ci=True)
        self.assertEqual(code, 1, out)

    def test_a_batch_rem_is_a_comment_only_as_a_whole_word(self):
        self.red("bin/y.bat", "rem fine\nset bundle=1\n", "bin/y.bat:2")
        self.red("bin/z.cmd", "remote_bundle=1\n", "bin/z.cmd:1")  # `rem` at a line start is a comment only as a whole word

    def test_a_here_string_or_shift_does_not_open_a_heredoc(self):
        self.red("bin/x.sh", "cat <<< word\nbundle=1\n", "bin/x.sh:2")
        self.red("bin/y.sh", "echo $((1 << n))\nbundle=1\n", "bin/y.sh:2")
        self.red("bin/z.sh", "echo $((1<<n))\nbundle=1\n", "bin/z.sh:2")
        self.green("bin/w.sh", "cat <<EOF\nthe handover\nEOF\nfine=1\n")

    def test_yaml_keys_beside_a_block_quoted_keys_and_flow_lists(self):
        self.red("actions/x.yml", "steps:\n  - run: |\n      echo a handover\n    bundle: x\n", "actions/x.yml:4")
        self.green("actions/v.yml", "steps:\n  - run: |\n      echo a handover\n    shell: bash\n")
        self.red("actions/y.yml", '"bundle": 1\n', "actions/y.yml:1")
        self.green("actions/z.yml", 'args: ["--msg", "the bundle failed"]\n')
        self.red("actions/w.yml", "args: [bundle, x]\n", "actions/w.yml:1")

    def test_a_division_after_an_increment_is_not_a_regex(self):
        self.red("actions/x.mjs", "let a = i++ / 2; const bundle = b / c;\n", "actions/x.mjs:1")
        self.red("actions/y.mjs", "let a = i-- / 2; const bundle = b / c;\n", "actions/y.mjs:1")

    def test_a_jsx_self_closing_tag_does_not_hide_the_next_tag(self):
        self.red("actions/x.jsx", "const p = <Foo a={x} /><Bundle />;\n", "actions/x.jsx:1")

    def test_a_nested_template_literal_is_one_string(self):
        self.green("actions/x.mjs", "const t = `a ${c ? `the bundle` : ''} b`;\nconst fine = 1;\n")
        self.red("actions/y.mjs", "const t = `a ${c ? `x` : ''} b`;\nconst bundle = 1;\n", "actions/y.mjs:2")
        self.red("actions/z.mjs", "const t = `a ${f({k: `x\ny`})}\nb`;\nconst bundle = 1;\n", "actions/z.mjs:4")

    def test_powershell_here_string_body_is_prose(self):
        self.green("bin/x.ps1", "$m = @'\nthe bundle note\n'@\n$fine = 1\n")
        self.red("bin/y.ps1", '$m = @"\nthe note\n"@\n$bundle = 1\n', "bin/y.ps1:4")

    def test_the_transcript_folder_name_passes(self):
        self.green("hooks/x.py", 'D = "subagents"\n')

    # Concept pages: the generated block between the markers is not read; the hand-written parts are

    CONCEPT = CONCEPTS_DIR + "/guards.md"
    README = CONCEPTS_DIR + "/README.md"
    SLUG = "handover-notes-record"  # a record slug that holds the "not" name `handover`

    def concept_page(self, head, block, tail="", title="# Concept: guards"):
        """A concept page as the generator writes it: a hand-written head, `## Members`, one marker pair around the
        generated block, then a hand-written tail."""
        return (title + "\n\n" + head + "\n\n## Members\n\n- ruling: one-rule\n\n## Rulings\n\n"
                + CONCEPT_BEGIN + "\nBuilt from store commit " + "0" * 40 + "\n\n" + block + CONCEPT_END + "\n" + tail)

    def assert_side(self, page, text, inside):
        """Scope before subject: `text` sits inside the generated block of `page`, or outside it, as the case says."""
        begin, end = concept_block_span(page)
        self.assertEqual(begin < page.index(text) < end, inside,
                         "scope: %r is not %s the generated block" % (text, "inside" if inside else "outside"))

    def test_record_slug_in_the_generated_block_is_not_a_finding(self):
        line = "- `%s`: the record's first ruling." % self.SLUG
        page = self.concept_page("Purpose text.", line + "\n")
        self.assertTrue(is_concept_page(self.CONCEPT), "scope: %s is not a concept page" % self.CONCEPT)
        self.assert_side(page, line, inside=True)
        code, out = self.change(self.CONCEPT, page)
        self.assertEqual(code, 0, out)

    def test_rule_anchor_in_the_generated_block_is_not_a_finding(self):
        line = "- Ruling text that cites `rule:handover-rule`."
        page = self.concept_page("Purpose text.", line + "\n")
        self.assertTrue(is_concept_page(self.CONCEPT), "scope: %s is not a concept page" % self.CONCEPT)
        self.assert_side(page, line, inside=True)
        code, out = self.change(self.CONCEPT, page)
        self.assertEqual(code, 0, out)

    def test_ruling_text_in_the_generated_block_is_not_a_finding(self):
        # Control: prose is never read.
        line = "- The owner ruled that a handover and a bundle stay out of this concept."
        page = self.concept_page("Purpose text.", line + "\n")
        self.assert_side(page, line, inside=True)
        code, out = self.change(self.CONCEPT, page)
        self.assertEqual(code, 0, out)

    def test_not_word_in_the_hand_written_head_is_still_a_finding(self):
        # Control: a slug outside the block is read. The block's copy of the slug must not hide it.
        head = "Purpose: read `%s` before a change." % self.SLUG
        page = self.concept_page(head, "- `%s`: the record's first ruling.\n" % self.SLUG)
        self.assert_side(page, head, inside=False)
        code, out = self.change(self.CONCEPT, page)
        self.assertEqual(code, 1, out)
        self.assertIn("%s:%d:" % (self.CONCEPT, page.split("\n").index(head) + 1), out)

    def test_not_word_after_the_block_is_still_a_finding(self):
        # Control: a slug after the end marker is read.
        tail = "Trailing note: `%s`." % self.SLUG
        page = self.concept_page("Purpose text.", "- Ruling text.\n", tail + "\n")
        self.assert_side(page, tail, inside=False)
        code, out = self.change(self.CONCEPT, page)
        self.assertEqual(code, 1, out)
        self.assertIn("%s:%d:" % (self.CONCEPT, page.split("\n").index(tail) + 1), out)

    def test_concepts_readme_block_is_checked_as_prose(self):
        # Control: the README is not a concept page, so its block is read like any other prose.
        self.assertFalse(is_concept_page(self.README), "scope: %s is a concept page" % self.README)
        line = "- `%s`: generated into the folder README." % self.SLUG
        page = self.concept_page("Folder purpose.", line + "\n", title="# Concepts")
        self.assert_side(page, line, inside=True)
        code, out = self.change(self.README, page)
        self.assertEqual(code, 1, out)
        self.assertIn("%s:%d:" % (self.README, page.split("\n").index(line) + 1), out)

    def test_markers_outside_the_concept_folder_exempt_nothing(self):
        # Control: only the pages of the concept folder have the exemption.
        path = "docs/notes.md"
        line = "- `%s`: generated." % self.SLUG
        page = self.concept_page("Purpose text.", line + "\n")
        self.assertFalse(is_concept_page(path), "scope: %s is a concept page" % path)
        code, out = self.change(path, page)
        self.assertEqual(code, 1, out)
        self.assertIn("%s:%d:" % (path, page.split("\n").index(line) + 1), out)


class KeptNameTests(Fixture):
    """A kept name passes, and only the names a row keeps. A row keeps the exact spellings its meaning marks, as
    the review log row keeps its slug: the backticked name, then ` stays`. A kept flag also keeps its argparse
    attribute: `--fix-check` keeps `args.fix_check`. Every other spelling of
    the words stays flagged, and a kept name of one row never unflags another row's "not" name."""
    KEPT = ("| review log | A reviewer's PR comment with the rounds. Its slug `pr-review-record` stays. "
            "Its function `review_record` stays. Its function `review_record_problem` stays. "
            "| `rule:one-rule` | `review record` |\n"
            "| fix verifier | The reviewer that verifies one fix. Its flag `--fix-check` stays. "
            "| `rule:one-rule` | `fix check` |\n")
    BARE = ("| review log | A reviewer's PR comment with the rounds. | `rule:one-rule` | `review record` |\n"
            "| fix verifier | The reviewer that verifies one fix. | `rule:one-rule` | `fix check` |\n")

    def setUp(self):
        super().setUp()
        self.put("GLOSSARY.md", HEAD + ROWS + self.KEPT)

    # Kept names pass

    def test_backticked_kept_slug_on_a_markdown_line_passes(self):
        code, out = self.change("docs/notes.md", "Each PR keeps its `pr-review-record`.\n")
        self.assertEqual(code, 0, out)

    def test_kept_flag_and_attribute_in_code_pass(self):
        code, out = self.change(
            "merge/merge_probe.py",
            'import argparse\n\nP = argparse.ArgumentParser()\nP.add_argument("--fix-check", action="store_true")\n'
            "args = P.parse_args()\nif args.fix_check:\n    pass\n")
        self.assertEqual(code, 0, out)

    def real_glossary(self):
        """Put the repo's own GLOSSARY.md in the temp tree. Scope first: the review log row must list `review record`
        as a "not" name, so each case below reads the row it names."""
        with open(os.path.join(os.path.dirname(HERE), "GLOSSARY.md"), encoding="utf-8") as f:
            text = f.read()
        rows_ = {term: list(names) for term, _homes, names in load_check().rows(text)}
        self.assertIn("review record", rows_.get("review log", []), "scope: the review log row lacks 'review record'")
        self.put("GLOSSARY.md", text)
        return text

    def problems_of(self, out, rel):
        """The problems the check gives for one changed file, without the prefix. The temp tree holds no homes of
        the real rows, so every run also prints home lines: a case reads only the lines that name its own file."""
        prefix = "check_glossary: FAIL: " + rel + ":"
        return [line[len("check_glossary: FAIL: "):] for line in out.splitlines() if line.startswith(prefix)]

    def test_kept_function_names_in_code_pass(self):
        code, out = self.change(
            "merge/merge_probe.py",
            "def review_record_problem(run):\n    return None\n")
        self.assertEqual(code, 0, out)

    def test_a_bare_def_review_record_is_flagged_by_the_real_glossary(self):
        """The real glossary keeps `review_record` only while the name stays there. A bare `def review_record` is the
        review log's "not" name in code, so it is flagged."""
        self.real_glossary()
        _code, out = self.change("merge/merge_probe.py", "def review_record(run):\n    return None\n")
        self.assertEqual(
            self.problems_of(out, "merge/merge_probe.py"),
            ["merge/merge_probe.py:1: name review_record uses 'review record'; the glossary name is 'review log'"],
            "the bare def review_record was not flagged: the real glossary keeps the name")

    def test_a_review_record_attribute_of_the_kept_flag_passes_by_the_real_glossary(self):
        """The review log keeps its flag `--review-record`, and argparse derives `review_record` from it. So
        `a.review_record` passes with or without the kept function name."""
        self.real_glossary()
        _code, out = self.change(
            "merge/merge_probe.py",
            'import argparse\n\nP = argparse.ArgumentParser()\nP.add_argument("--review-record", action="store_true")\n'
            "a = P.parse_args()\nif a.review_record:\n    pass\n")
        self.assertEqual(self.problems_of(out, "merge/merge_probe.py"), [],
                         "the kept flag's attribute a.review_record was flagged")

    def test_a_stamp_call_in_an_mjs_file_passes_by_the_real_glossary(self):
        """The Verified line row keeps `stamp` as the name of the tool in actions/stamp, so a stamp call in an .mjs
        file passes. A kept name unflags nothing else: `gate` in the same file still refuses."""
        kept = "`stamp` stays as the name of the tool in actions/stamp"
        text = self.real_glossary()
        row = next(line for line in text.splitlines() if line.startswith("| Verified line |"))
        self.assertIn(kept, row, "scope: the Verified line row does not keep `stamp` as the tool's name")
        _code, out = self.change("actions/probe_call.mjs", "stamp(root, config);\nconst g = 'gate';\n")
        found = self.problems_of(out, "actions/probe_call.mjs")
        self.assertTrue(found, out)
        self.assertTrue(all(p.startswith("actions/probe_call.mjs:2:") for p in found), found)

    def test_a_kept_flag_read_as_an_attribute_of_any_object_passes(self):
        code, out = self.change(
            "merge/merge_probe.py",
            'import argparse\n\nP = argparse.ArgumentParser()\nP.add_argument("--fix-check", action="store_true")\n'
            "a = P.parse_args()\nif a.fix_check:\n    pass\n")
        self.assertEqual(code, 0, out)

    # Controls: names the rows do not keep stay flagged, and a kept name unflags nothing beside it

    def test_other_spellings_of_a_kept_name_stay_flagged(self):
        """The fix verifier keeps `--fix-check` and its argparse attribute only. Any other spelling of the
        same words is its "not" name, in code, a path, an anchor and a hook message alike."""
        cases = (
            ("merge/spell_class.py", "class FixCheck:\n    pass\n",
             "merge/spell_class.py:1: name FixCheck uses 'fix check'; the glossary name is 'fix verifier'"),
            ("merge/spell_upper.py", "FIX_CHECK = 1\n",
             "merge/spell_upper.py:1: name FIX_CHECK uses 'fix check'; the glossary name is 'fix verifier'"),
            ("merge/spell_def.py", "def fix_check():\n    return 1\n",
             "merge/spell_def.py:1: name fix_check uses 'fix check'; the glossary name is 'fix verifier'"),
            ("merge/spell_bare.py", "fix_check = 1\n",
             "merge/spell_bare.py:1: name fix_check uses 'fix check'; the glossary name is 'fix verifier'"),
            ("CLAUDE.md", CLAUDE_MD + "Two.<!-- rule:fix-check -->\n",
             "CLAUDE.md:4: anchor fix-check uses 'fix check'; the glossary name is 'fix verifier'"),
            ("docs/review-record/x.md", "A note.\n",
             "docs/review-record/x.md uses 'review record'; the glossary name is 'review log'"),
            ("hooks/spell_msg.py", 'MSG = "Fix check."\n',
             "hooks/spell_msg.py:1: message 'Fix check.' uses 'fix check'; the glossary name is 'fix verifier'"),
        )
        for rel, text, problem in cases:
            with self.subTest(path=rel):
                _code, out = self.change(rel, text)
                self.assertIn(problem, out)

    def test_a_row_not_name_sharing_words_with_a_kept_name_stays_flagged(self):
        """Row batch log's "not" name `pr review` shares words with the review log's kept slug. The kept slug keeps
        only the review log's own names, so the slug still flags for batch log. A line with no slug passes first,
        so the glossary itself is clean."""
        self.put("GLOSSARY.md", HEAD + ROWS + self.KEPT
                 + "| batch log | Lane PRs that merge together. | `rule:one-rule` | `pr review` |\n")
        code, out = self.change("docs/control.md", "Each PR keeps its review log.\n")
        self.assertEqual(code, 0, out)
        _code, out = self.change("docs/notes.md", "Each PR keeps its `pr-review-record`.\n")
        self.assertIn("docs/notes.md:1: slug pr-review-record uses 'pr review'; the glossary name is 'batch log'", out)

    def test_a_longer_name_holding_a_kept_name_is_still_flagged(self):
        code, out = self.change("merge/merge_probe.py", "fix_check_helper = 1\nreview_record_helper = 2\n")
        self.assertEqual(code, 1, out)
        self.assertIn("merge/merge_probe.py:1", out)
        self.assertIn("merge/merge_probe.py:2", out)

    def test_a_longer_attribute_holding_a_kept_name_stays_flagged(self):
        """Kept names match whole and in their own spelling. `a.pr_review_record` holds the slug's words and
        `a.fix_check_helper` holds the flag's attribute, so both stay flagged. The slug `pr-review-record` is no
        flag, so it derives no attribute: `a._review_record` stays flagged too."""
        self.real_glossary()
        _code, out = self.change(
            "merge/merge_probe.py",
            "a = P.parse_args()\nx = a.pr_review_record\ny = a.fix_check_helper\nz = a._review_record\n")
        self.assertEqual(self.problems_of(out, "merge/merge_probe.py"), [
            "merge/merge_probe.py:2: name pr_review_record uses 'review record'; the glossary name is 'review log'",
            "merge/merge_probe.py:3: name fix_check_helper uses 'fix check'; the glossary name is 'fix verifier'",
            "merge/merge_probe.py:4: name _review_record uses 'review record'; the glossary name is 'review log'",
        ], "a longer attribute holding a kept name was not flagged")

    def test_an_unkept_slug_beside_a_kept_one_is_still_flagged(self):
        """The Markdown slug reader still runs on this line: the unkept slug is named."""
        code, out = self.change("docs/notes.md", "Keep `pr-review-record`, not `review-record-helper`.\n")
        self.assertEqual(code, 1, out)
        self.assertIn("docs/notes.md:1", out)
        self.assertIn("review-record-helper", out)

    def test_a_kept_name_on_a_line_does_not_unflag_another_rows_not_name(self):
        """The kept slug is row review log's. `handover` is row handoff's "not" name, and a bare `fix_check` is the
        fix verifier's flag spelled as a name. Both stay flagged beside the slug."""
        code, out = self.change("merge/merge_probe.py", 'label = "pr-review-record"; handover = 1; fix_check = 1\n')
        self.assertEqual(code, 1, out)
        self.assertIn("merge/merge_probe.py:1", out)
        self.assertIn("handover", out)
        self.assertIn("merge/merge_probe.py:1: name fix_check uses 'fix check'; the glossary name is 'fix verifier'",
                      out)

    # The kept list comes from the glossary file

    def test_the_kept_list_comes_from_the_glossary_file(self):
        """The same two lines pass under the kept glossary and fail under one with no kept marker."""
        self.put("merge/merge_probe.py", 'P.add_argument("--fix-check")\nargs.fix_check\n')
        code, out = self.run_check("merge/merge_probe.py")
        self.assertEqual(code, 0, out)
        self.put("GLOSSARY.md", HEAD + ROWS + self.BARE)
        code, out = self.run_check("merge/merge_probe.py")
        self.assertEqual(code, 1, out)
        self.assertIn("merge/merge_probe.py:1", out)
        self.assertIn("merge/merge_probe.py:2", out)


class CommentNameTests(Fixture):
    """A "not" name in a guard case name or in a comment of a code file fails, on an added line only. Docstrings and
    Markdown stay prose. A name the glossary keeps (`--fix-check`, `Fix check`, `(fix check)`), a platform name and a
    `(this sense)` name pass. Strings are never comments, whatever opener they hold."""
    EXTRA = ("| fix verifier | The reviewer that verifies one fix. Its flag `--fix-check` stays. `Fix check` stays. "
             "`(fix check)` stays. | `rule:one-rule` | `fix check` |\n"
             "| refuse | What a guard does. | `rule:one-rule` | `deny` |\n"
             "| helper | A worker that runs one task. | `rule:one-rule` | `worker (this sense)` |\n")
    LABEL_FILE = "tests/guard/s9001-x.py"
    red = CodeNameTests.red  # the one home of the red and green helpers
    green = CodeNameTests.green

    def setUp(self):
        super().setUp()
        self.put("GLOSSARY.md", HEAD + ROWS + self.EXTRA)

    def only_lines(self, rel, text, lines, kind="comment"):
        """The change fails with `kind` findings on exactly `lines` of `rel`."""
        code, out = self.change(rel, text)
        self.assertEqual(code, 1, out)
        got = [int(n) for n in re.findall(re.escape(rel) + r":(\d+): " + kind + " uses", out)]
        self.assertEqual(got, list(lines), out)

    # A comment, per language

    def test_a_not_name_in_a_python_comment_fails(self):
        self.red("lib/x.py", "# the handover note\nx = 1\n",
                 "lib/x.py:1: comment uses 'handover'; the glossary name is 'handoff'")
        self.red("lib/y.py", "x = 1  # a handover\n", "lib/y.py:1: comment uses 'handover'")

    def test_a_not_name_in_a_javascript_comment_fails(self):
        self.red("actions/x.mjs", "// a handover\nconst a = 1;\n", "actions/x.mjs:1: comment uses 'handover'")
        self.only_lines("actions/y.js", "/* the note\n   of a handover */\nconst a = 1;\n", [2])
        self.red("actions/z.js", "const a = 1; // a handover\n", "actions/z.js:1: comment uses")

    def test_a_not_name_in_a_shell_comment_fails(self):
        self.red("bin/x.sh", "# a handover\nx=1\n", "bin/x.sh:1: comment uses 'handover'")

    def test_a_not_name_in_a_powershell_comment_fails(self):
        self.red("bin/x.ps1", "# a handover\n$x = 1\n", "bin/x.ps1:1: comment uses 'handover'")
        self.only_lines("bin/y.ps1", "<# the note\nof a handover #>\n$x = 1\n", [2])

    def test_a_not_name_in_a_yaml_comment_fails(self):
        self.red("actions/x.yml", "# a handover\nkey: v\n", "actions/x.yml:1: comment uses 'handover'")

    def test_a_not_name_in_a_batch_comment_fails(self):
        self.red("bin/x.cmd", "rem a handover\nset x=1\n", "bin/x.cmd:1: comment uses 'handover'")
        self.red("bin/y.cmd", ":: a handover\nset x=1\n", "bin/y.cmd:1: comment uses 'handover'")

    # Prose that is not read

    def test_a_python_docstring_and_markdown_stay_prose(self):
        self.green("lib/x.py", '"""The handover is prose.\n# a handover\n"""\nx = 1\n')
        self.green("docs/n.md", "A handover note.\n<!-- a handover -->\n")

    # Names that pass

    def test_kept_platform_and_this_sense_names_pass_in_a_comment(self):
        self.green("lib/x.py", "# pass --fix-check to it\n# Fix check lifts a round\n# the (fix check) form\n"
                                 "# deny the act\n# a worker thread\nx = 1\n")
        self.green("actions/x.mjs", "// pass --fix-check to it\n// Fix check lifts a round\n// deny the act\nconst a = 1;\n")
        # A comment may cite a file path or a record slug that exists
        self.put("actions/handover/test_handover.mjs", "const a = 1;\n")
        for kind in ("decisions", "debts", "notes"):
            self.put("docs/%s/handover-%s.md" % (kind, kind), "x\n")
        self.commit()  # on the base, so their own paths are not part of a later change
        self.green("lib/x.py", "# cases: actions/handover/test_handover.mjs\n"
                               "# run (`actions/handover/test_handover.mjs`).\n"
                               "# see handover-decisions, `handover-debts` and handover-notes.\nx = 1\n")
        self.green("actions/y.mjs", "// see actions/handover/test_handover.mjs (handover-notes)\nconst a = 1;\n")
        # A made-up path or slug is prose, and so is the name beside a real cite
        self.only_lines("lib/z.py", "# see actions/handover/nothing.mjs\n# see handover-nothing\n"
                                    "# a handover: actions/handover/test_handover.mjs\nx = 1\n", [1, 2, 3])

    def test_other_spellings_of_a_kept_name_stay_flagged_in_a_comment(self):
        self.red("lib/x.py", "# run the fix check here\nx = 1\n", "lib/x.py:1: comment uses 'fix check'")
        self.red("lib/y.py", "# the --fix-check-line flag\nx = 1\n", "lib/y.py:1: comment uses 'fix check'")
        self.red("lib/z.py", "# a FixCheck object\nx = 1\n", "lib/z.py:1: comment uses 'fix check'")

    def test_glossary_ok_skips_a_comment(self):
        self.green("lib/x.py", "# a handover glossary-ok: the platform spells it so\nx = 1\n")

    def test_a_comment_on_an_unchanged_line_passes(self):
        self.put("lib/x.py", "# an old handover\nx = 1\n")
        self.base_repo()
        self.put("lib/x.py", "# an old handover\nx = 1\ny = 2\n")
        self.commit()
        code, out = self.run_check()
        self.assertEqual(code, 0, "an unchanged comment was read\n" + out)
        self.put("lib/x.py", "# an old handover\nx = 1\ny = 2\n# a new handover\n")
        self.commit()
        code, out = self.run_check()
        self.assertEqual(code, 1, "scope: an added comment must fail\n" + out)
        self.assertIn("lib/x.py:4: comment uses", out)
        self.assertNotIn("lib/x.py:1:", out)

    def test_an_uncommitted_added_comment_fails_the_whole_run(self):
        self.put("lib/x.py", "x = 1\n")
        self.base_repo()
        self.put("lib/x.py", "x = 1\n# a handover\n")
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("lib/x.py:2: comment uses 'handover'", out)

    def test_a_whole_file_run_reads_every_line(self):
        self.put("lib/x.py", "# an old handover\nx = 1\n")
        self.put("tests/guard/s9002-y.py", 'add("an old handover case", f)\n')
        code, out = self.run_check("lib/x.py", "tests/guard/s9002-y.py")
        self.assertEqual(code, 1, out)
        self.assertIn("lib/x.py:1: comment uses 'handover'", out)
        self.assertIn("tests/guard/s9002-y.py:1: case name uses 'handover'", out)

    # Scanner traps (rule building-scanner-respects-strings): a string is no comment, a comment is found after it

    def test_python_hash_in_a_string_or_docstring_is_no_comment(self):
        self.green("lib/x.py", 'a = "# a handover"\nb = "x # a handover"\nx = 1\n')
        self.green("lib/y.py", 'T = """\n# fix check\n# fix check\n"""\nx = 1\n')
        self.only_lines("lib/z.py", 'a = "# a handover"\n# a handover\n', [2])

    def test_python_lone_quote_in_a_comment_opens_no_string(self):
        self.only_lines("lib/x.py", "# don't use fix check\nx = 1\n# a fix check\n", [1, 3])

    def test_javascript_openers_in_a_string_or_template_are_no_comment(self):
        self.green("actions/x.mjs", 'const u = "see // a handover";\nconst v = "/* a handover */";\nconst w = 1;\n')
        self.green("actions/y.mjs", "const t = `a\n// fix check\n/* fix check */\n`;\nconst f = 1;\n")
        self.only_lines("actions/z.mjs", 'const u = "// a handover";\n// a handover\n', [2])

    def test_javascript_lone_quote_in_a_comment_or_jsx_text_opens_no_string(self):
        self.only_lines("actions/x.mjs", "// don't use fix check\n// a fix check\n", [1, 2])
        self.only_lines("actions/y.jsx", "const p = <p>Don't</p>;\n// fix check\n", [2])

    def test_shell_hash_in_a_string_or_heredoc_is_no_comment(self):
        self.green("bin/x.sh", 'echo "# a handover"\nx=1\n')
        self.green("bin/y.sh", "cat <<EOF\n# a handover\nEOF\nx=1\n")
        self.only_lines("bin/z.sh", 'echo "# a handover"\n# a handover\n', [2])

    def test_shell_lone_quote_opens_no_string(self):
        self.only_lines("bin/x.sh", "echo don't\n# a handover\n", [2])
        self.only_lines("bin/y.sh", "# don't a handover\n# a handover\n", [1, 2])

    # A guard case name

    def test_a_not_name_in_a_guard_case_label_fails(self):
        rel = self.LABEL_FILE
        self.red(rel, 'add("the handover case", f)\n', rel + ":1: case name uses 'handover'; the glossary name is 'handoff'")
        self.red("tests/guard/s9003-y.py", 'add(f"the handover case {x}", f)\n', "tests/guard/s9003-y.py:1: case name uses")
        self.red("tests/guard/s9004-z.py", 'add("the handover case %s" % x, f)\n', "tests/guard/s9004-z.py:1: case name uses")
        self.red("tests/guard/s9005-w.py", 'sh("a", f)\ncheck("the handover case", f)\nlb_add("a handover case", f)\n',
                 "tests/guard/s9005-w.py:2: case name uses", "tests/guard/s9005-w.py:3: case name uses")
        # A label wrapped over several lines: an added continuation line alone is read, a line past the label is not
        for n, before, after in (
                (6, 'add(\n    "a "\n    "case",\n    1)\n', 'add(\n    "a "\n    "handover case",\n    1)\n'),
                (7, 'add("a " +\n    "case",\n    1)\n', 'add("a " +\n    "handover case",\n    1)\n'),
                (8, 'add(f"a {x} "\n    f"case",\n    1)\n', 'add(f"a {x} "\n    f"handover case",\n    1)\n')):
            wrapped = "tests/guard/s900%d-v.py" % n
            code, out = self.change(wrapped, before)
            self.assertEqual(code, 0, "scope: the base label is clean\n" + out)
            code, out = self.change(wrapped, after)
            self.assertEqual(code, 1, "the added continuation line of %s was not read\n%s" % (wrapped, out))
            self.assertIn(wrapped + ":1: case name uses 'handover'", out)
        past = "tests/guard/s9009-u.py"
        code, out = self.change(past, 'add(\n    "a handover case",\n    1)\n')
        self.assertEqual(code, 1, "scope: the old label holds the name\n" + out)
        code, out = self.change(past, 'add(\n    "a handover case",\n    2)\n')
        self.assertEqual(code, 0, "an added line past the label was counted as the label\n" + out)

    def test_a_not_name_in_a_wrapped_case_label_fails(self):
        rel = self.LABEL_FILE
        self.only_lines(rel, 'def tgt(name):\n    add(name, f)\n\n\ntgt("the handover case")\n', [5], "case name")

    def test_a_kept_name_a_non_literal_and_other_files_pass_in_a_case_label(self):
        self.green(self.LABEL_FILE, 'add("Fix check lifts a round", f)\nadd(name, f)\nadd("a fine case", f)\n')
        self.green("lint/x.py", 'add("the handover case", f)\n')
        self.green("tests/other/s1.py", 'add("the handover case", f)\n')

    def test_a_case_label_on_an_unchanged_line_or_with_glossary_ok_passes(self):
        self.put(self.LABEL_FILE, 'add("an old handover case", f)\n')
        self.base_repo()
        self.put(self.LABEL_FILE, 'add("an old handover case", f)\nadd("a fine case", f)\n'
                                  'add("a handover case", f)  # glossary-ok: the platform spells it so\n')
        self.commit()
        code, out = self.run_check()
        self.assertEqual(code, 0, out)


class MovedLineTests(Fixture):
    """A line the diff moves is not new. A line counts as moved only when the same diff deletes that exact text,
    from a file this check scans. A file the check skips (SKIP_CODE) is no source of a move.

    Each case writes the base files, then the change: `source` (hooks/x.py by default) is rewritten to `keep`
    (None deletes it) and the pieces are added. The change first proves its own state: each piece is a new file,
    not a rename, and each line of `source` that the change takes out is deleted. Only then does the check run."""

    KEEP = "def keep_it():\n    pass\n"
    MOVED = "def bundle_old():\n    pass\n"
    ANCHOR = "# see rule:bundle-check\n"

    def setUp(self):
        super().setUp()
        self.put("GLOSSARY.md", HEAD + ROWS + CodeNameTests.EXTRA)

    def split(self, base, pieces, keep=None, source="hooks/x.py"):
        for rel, text in base.items():
            self.put(rel, text)
        self.base_repo()
        if keep is None:
            os.remove(os.path.join(self.tree, *source.split("/")))
        else:
            self.put(source, keep)
        for rel, text in pieces.items():
            self.put(rel, text)
        self.commit()
        status = self.git("diff", "-M", "--name-status", "origin/main")
        for rel in pieces:
            self.assertIn("A\t%s\n" % rel, status, "fixture state: %s is not a new file\n%s" % (rel, status))
        patch = self.git("diff", "-U0", "-M", "origin/main")
        kept = (keep or "").splitlines()
        for row in base[source].splitlines():
            if row.strip() and row not in kept:
                self.assertIn("\n-" + row + "\n", patch, "fixture state: the base line is not deleted: " + row)
        return self.run_check()

    def test_identifier_moved_into_a_new_file_is_clean(self):
        code, out = self.split({"hooks/x.py": self.MOVED + "\n\n" + self.KEEP},
                               {"tests/guard/x.py": self.MOVED}, keep=self.KEEP)
        self.assertEqual(code, 0, "moved identifier counted as added\n" + out)

    def test_new_identifier_beside_a_move_still_fails(self):
        code, out = self.split({"hooks/x.py": self.MOVED + "\n\n" + self.KEEP},
                               {"tests/guard/x.py": self.MOVED, "tests/guard/y.py": "def bundle_fresh():\n    pass\n"},
                               keep=self.KEEP)
        self.assertEqual(code, 1, out)
        self.assertIn("tests/guard/y.py:1", out)

    def test_identifier_the_base_holds_in_an_untouched_file_still_fails(self):
        code, out = self.split({"hooks/x.py": self.MOVED + "\n\n" + self.KEEP,
                                "hooks/keep.py": "def bundle_new():\n    pass\n"},
                               {"tests/guard/x.py": self.MOVED, "tests/guard/copy.py": "def bundle_new():\n    pass\n"},
                               keep=self.KEEP)
        self.assertEqual(code, 1, out)
        self.assertIn("tests/guard/copy.py:1", out)

    def test_rule_anchor_changed_while_moved_still_fails(self):
        code, out = self.split({"hooks/x.py": self.ANCHOR + self.MOVED + "\n\n" + self.KEEP},
                               {"tests/guard/x.py": self.ANCHOR.replace("check\n", "check.\n"),
                                "tests/guard/y.py": self.MOVED},
                               keep=self.KEEP)
        self.assertEqual(code, 1, out)
        self.assertIn("tests/guard/x.py:1", out)

    def test_name_deleted_from_a_skipped_file_and_added_in_code_still_fails(self):
        code, out = self.split({"docs/records.md": self.MOVED + "\n\n" + self.KEEP},
                               {"tests/guard/x.py": self.MOVED}, keep=self.KEEP, source="docs/records.md")
        self.assertEqual(code, 1, "a name deleted from a file the check skips excused its copy in code\n" + out)
        self.assertIn("tests/guard/x.py:1", out, "the copy in code was not flagged\n" + out)


class UncommittedTests(Fixture):
    """The check judges the tree as it will be pushed: committed changes, staged and unstaged edits, and each
    untracked file in a folder that already holds tracked files. A root file, a file in a new top-level folder
    and an ignored file are not part of the change. Each case checks the file's git state before the check runs,
    so a green case cannot pass because its file was never written."""

    IGNORE = "__pycache__/\n"  # the check imports its modules, so each run writes bytecode into lint/ and hooks/

    def setUp(self):
        super().setUp()
        self.put("GLOSSARY.md", HEAD + ROWS + CodeNameTests.EXTRA)
        self.put(".gitignore", self.IGNORE)
        self.put("docs/debts/README.md", "# Debts\n")

    def porcelain(self):
        """The git status entries, `XY path`, untracked files listed one by one. NUL-separated: no quoting."""
        r = subprocess.run(["git", "status", "--porcelain", "-z", "--untracked-files=all"], cwd=self.tree,
                           capture_output=True, encoding="utf-8", check=True)
        return [e for e in r.stdout.split("\0") if e]

    def assertState(self, entry):
        """Assert the fixture is in the state a case names: git status holds `entry`."""
        self.assertIn(entry, self.porcelain(), "fixture state: git status has no '%s'" % entry)

    def test_untracked_record_with_avoided_word_fails(self):
        self.base_repo()
        self.put("docs/debts/new-debt.md", "Fix in `block-the-act-early`.\n")
        self.assertState("?? docs/debts/new-debt.md")
        code, out = self.run_check()
        self.assertEqual(code, 1, "an untracked record's avoided word passed\n" + out)
        self.assertIn("docs/debts/new-debt.md:1", out, "the untracked record's line was not read\n" + out)

    def test_untracked_file_with_a_space_in_its_name_is_read(self):
        self.base_repo()
        self.put("docs/debts/new debt.md", "Fix in `block-the-act-early`.\n")
        self.assertState("?? docs/debts/new debt.md")
        code, out = self.run_check()
        self.assertEqual(code, 1, "an untracked file with a space in its name passed\n" + out)
        self.assertIn("docs/debts/new debt.md:1", out, "the spaced file's line was not read\n" + out)

    def test_unstaged_edit_with_avoided_word_fails(self):
        self.put("hooks/x.py", "x = 1\n")
        self.base_repo()
        self.put("hooks/x.py", "x = 1\nbundle = 2\n")
        self.assertState(" M hooks/x.py")
        code, out = self.run_check()
        self.assertEqual(code, 1, "an unstaged edit's added line passed\n" + out)
        self.assertIn("hooks/x.py:2", out, "the unstaged edit's line was not read\n" + out)

    def test_staged_add_with_avoided_word_fails(self):
        self.base_repo()
        self.put("hooks/y.py", "bundle = 1\n")
        self.git("add", "hooks/y.py")
        self.assertState("A  hooks/y.py")
        code, out = self.run_check()
        self.assertEqual(code, 1, "a staged add's line passed\n" + out)
        self.assertIn("hooks/y.py:1", out, "the staged add's line was not read\n" + out)

    def test_untracked_scratch_file_at_the_root_passes(self):
        self.base_repo()
        self.put("scratch-notes.md", "Try `block-the-act-early` here.\n")
        self.assertState("?? scratch-notes.md")
        code, out = self.run_check()
        self.assertEqual(code, 0, "a root scratch file counted as the change\n" + out)

    def test_untracked_file_that_gitignore_names_passes(self):
        self.put(".gitignore", self.IGNORE + "*.draft.md\n")
        self.base_repo()
        self.put("docs/new-debt.draft.md", "Fix in `block-the-act-early`.\n")
        r = subprocess.run(["git", "check-ignore", "-q", "docs/new-debt.draft.md"], cwd=self.tree)
        self.assertEqual(r.returncode, 0, "fixture state: the file is not ignored")
        code, out = self.run_check()
        self.assertEqual(code, 0, "an ignored file counted as the change\n" + out)

    def test_untracked_file_in_a_new_top_level_folder_passes(self):
        self.base_repo()
        self.put("newtop/notes.md", "Try `block-the-act-early` here.\n")
        self.assertState("?? newtop/notes.md")
        code, out = self.run_check()
        self.assertEqual(code, 0, "a file in a new top-level folder counted as the change\n" + out)

    def test_avoided_word_on_a_line_the_base_already_has_passes(self):
        self.put("hooks/x.py", "def bundle_old():\n    pass\n")
        self.base_repo()
        self.put("hooks/x.py", "def bundle_old():\n    pass\n\n\ndef fine():\n    pass\n")
        self.assertState(" M hooks/x.py")
        code, out = self.run_check()
        self.assertEqual(code, 0, "an unchanged line of an uncommitted file was read\n" + out)

    def test_clean_work_tree_after_the_base_passes(self):
        self.base_repo()
        self.assertEqual(self.porcelain(), [], "fixture state: the work tree is not clean")
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertNotIn("UNKNOWN", out)

    def test_committed_avoided_word_still_fails_beside_a_clean_untracked_file(self):
        self.base_repo()
        self.put("docs/debts/new-debt.md", "Fix in `block-the-act-early`.\n")
        self.commit()
        self.put("docs/debts/clean.md", "Fine.\n")
        self.assertState("?? docs/debts/clean.md")
        code, out = self.run_check()
        self.assertEqual(code, 1, "a committed avoided word passed\n" + out)
        self.assertIn("docs/debts/new-debt.md:1", out, "the committed line was not read\n" + out)

    def test_uncommitted_delete_and_rename_do_not_crash(self):
        self.put("hooks/gone.py", "x = 1\n")
        self.put("docs/old.md", "same text\n" * 20)
        self.base_repo()
        os.remove(os.path.join(self.tree, "hooks", "gone.py"))
        os.rename(os.path.join(self.tree, "docs", "old.md"), os.path.join(self.tree, "docs", "renamed.md"))
        self.assertState(" D hooks/gone.py")
        self.assertState("?? docs/renamed.md")
        code, out = self.run_check(ci=True)
        self.assertEqual(code, 0, "an uncommitted delete or rename failed the check\n" + out)
        self.assertNotIn("Traceback", out)
        self.assertNotIn("UNKNOWN", out)

    def test_tracked_symlink_replaced_by_a_file_with_an_avoided_slug_fails(self):
        self.make_symlink("handoff.md", "docs/link.md")
        self.base_repo()
        os.remove(os.path.join(self.tree, "docs", "link.md"))
        self.put("docs/link.md", "Fix in `block-the-act-early`.\n")
        self.assertState(" T docs/link.md")
        code, out = self.run_check()
        self.assertEqual(code, 1, "a symlink replaced by a file with an avoided slug passed\n" + out)
        self.assertIn("docs/link.md:1", out, "the replaced file's line was not read\n" + out)

    def test_untracked_utf16_file_is_unknown_and_red_in_ci(self):
        self.base_repo()
        with open(os.path.join(self.tree, "hooks", "wide.py"), "wb") as f:
            f.write("bundle = 1\n".encode("utf-16"))  # a byte-order mark, then UTF-16: no UTF-8 reading decodes it
        self.assertState("?? hooks/wide.py")
        code, out = self.run_check()
        self.assertIn("UNKNOWN", out, "an untracked file that will not decode passed silently\n" + out)
        code, out = self.run_check(ci=True)
        self.assertEqual(code, 1, "an untracked file that will not decode is not red in CI\n" + out)

    def test_untracked_cp1252_file_is_unknown_and_red_in_ci(self):
        self.base_repo()
        with open(os.path.join(self.tree, "docs", "debts", "latin.md"), "wb") as f:
            f.write(b"Caf\xe9 notes.\n")  # a cp1252 byte, not valid UTF-8
        self.assertState("?? docs/debts/latin.md")
        code, out = self.run_check()
        self.assertIn("UNKNOWN", out, "an untracked cp1252 file passed silently\n" + out)
        code, out = self.run_check(ci=True)
        self.assertEqual(code, 1, "an untracked cp1252 file is not red in CI\n" + out)

    def test_staged_file_does_not_make_an_untracked_neighbour_count(self):
        """newtop is new on base: only the index holds it, so its folder is not one that holds tracked files."""
        self.base_repo()
        self.put("newtop/a.md", "Fine.\n")
        self.git("add", "newtop/a.md")
        self.put("newtop/b.md", "Fix in `block-the-act-early`.\n")
        self.assertState("A  newtop/a.md")
        self.assertState("?? newtop/b.md")
        code, out = self.run_check()
        self.assertEqual(code, 0, "an untracked file in a folder that only the index holds was read\n" + out)

    def test_untracked_file_that_base_already_has_is_skipped(self):
        """docs/old.md is untracked now but kept, and its avoided slug is already on base: nothing is new."""
        self.put("docs/old.md", "Fix in `block-the-act-early`.\n")
        self.base_repo()
        self.git("rm", "-q", "--cached", "docs/old.md")
        self.assertState("D  docs/old.md")
        self.assertState("?? docs/old.md")
        code, out = self.run_check()
        self.assertEqual(code, 0, "an untracked file that base already has was read\n" + out)

    def git_starts(self):
        """The git processes the check starts with no arguments, counted from git's own trace.

        The trace file sits in .git, which git never lists as an untracked file."""
        trace = os.path.join(self.tree, ".git", "gls-trace.log")
        env = {k: v for k, v in os.environ.items() if k != "CI"}
        env["GIT_TRACE"] = trace
        subprocess.run([sys.executable, os.path.join(self.tree, "lint", "check_glossary.py")],
                       cwd=self.tree, capture_output=True, encoding="utf-8", env=env)
        self.assertTrue(os.path.isfile(trace), "fixture state: git wrote no trace")
        with open(trace, encoding="utf-8", errors="replace") as f:
            starts = sum(1 for line in f if "built-in: git " in line)
        self.assertGreater(starts, 0, "fixture state: the trace holds no git process")
        return starts

    def test_no_argument_run_starts_at_most_four_git_processes(self):
        self.put("hooks/x.py", "x = 1\n")
        self.base_repo()
        self.put("hooks/x.py", "x = 1\nfine = 2\n")
        self.put("docs/debts/clean.md", "Fine.\n")
        self.assertState(" M hooks/x.py")
        self.assertState("?? docs/debts/clean.md")
        starts = self.git_starts()
        self.assertLessEqual(starts, 4, "the check started %d git processes with no arguments; the budget is 4" % starts)

    def test_clean_symlink_to_file_type_change_is_read_without_unknown_in_ci(self):
        self.make_symlink("handoff.md", "docs/link.md")
        self.base_repo()
        os.remove(os.path.join(self.tree, "docs", "link.md"))
        self.put("docs/link.md", "Fine.\n")
        self.assertState(" T docs/link.md")
        code, out = self.run_check(ci=True)
        self.assertNotIn("UNKNOWN", out, "a clean symlink-to-file type change printed UNKNOWN\n" + out)
        self.assertEqual(code, 0, "a clean symlink-to-file type change failed in CI\n" + out)

    def test_clean_file_to_symlink_type_change_is_read_without_unknown_in_ci(self):
        self.put("docs/plain.md", "Fine.\n")
        self.base_repo()
        os.remove(os.path.join(self.tree, "docs", "plain.md"))
        self.make_symlink("handoff.md", "docs/plain.md")
        self.assertState(" T docs/plain.md")
        code, out = self.run_check(ci=True)
        self.assertNotIn("UNKNOWN", out, "a clean file-to-symlink type change printed UNKNOWN\n" + out)
        self.assertEqual(code, 0, "a clean file-to-symlink type change failed in CI\n" + out)

    def test_committed_bad_word_then_fixed_in_the_work_tree_fails(self):
        self.base_repo()
        self.put("docs/debts/x.md", "Fix in `block-the-act-early`.\n")
        self.commit()
        self.put("docs/debts/x.md", "Fine.\n")
        self.assertState(" M docs/debts/x.md")
        code, out = self.run_check()
        self.assertEqual(code, 1, "a committed avoided slug passed once fixed in the work tree\n" + out)
        self.assertIn("docs/debts/x.md:1", out, "the committed version's line was not read\n" + out)

    def test_committed_bad_word_then_deleted_from_the_work_tree_fails(self):
        self.base_repo()
        self.put("docs/debts/x.md", "Fix in `block-the-act-early`.\n")
        self.commit()
        os.remove(os.path.join(self.tree, "docs", "debts", "x.md"))
        self.assertState(" D docs/debts/x.md")
        code, out = self.run_check()
        self.assertEqual(code, 1, "a committed avoided slug passed once its file was deleted\n" + out)
        self.assertIn("docs/debts/x.md:1", out, "the committed version's line was not read\n" + out)

    def test_untracked_file_with_a_nul_and_invalid_utf8_is_skipped_quietly(self):
        """binary(): a NUL in the first 8 KB and no byte-order mark makes the file binary, so it is skipped."""
        self.base_repo()
        with open(os.path.join(self.tree, "docs", "debts", "blob.md"), "wb") as f:
            f.write(b"\x00\xff\x80 binary head\n" + "Fix in `block-the-act-early`.\n".encode("utf-8"))
        self.assertState("?? docs/debts/blob.md")
        code, out = self.run_check(ci=True)
        self.assertEqual(code, 0, "a binary untracked file failed the check\n" + out)
        self.assertNotIn("UNKNOWN", out, "a binary untracked file printed UNKNOWN\n" + out)

    def test_untracked_utf8_file_with_a_nul_is_still_read(self):
        """binary(): a file that decodes as UTF-8 is read even with a NUL in it."""
        self.base_repo()
        with open(os.path.join(self.tree, "docs", "debts", "nul.md"), "wb") as f:
            f.write(b"Fix in `block-the-act-early`.\n\x00\n")
        self.assertState("?? docs/debts/nul.md")
        code, out = self.run_check()
        self.assertEqual(code, 1, "a UTF-8 untracked file with a NUL passed unread\n" + out)
        self.assertIn("docs/debts/nul.md:1", out, "the NUL file's line was not read\n" + out)

    def test_binary_reads_the_file_under_the_root_it_gets(self):
        """A probe asks about a file of a child repo, so the same path in this repo must not answer."""
        child = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, child, ignore_errors=True)
        for name, data in (("pic.png", b"\x89PNG\x00\x1a"), ("plain.md", b"plain\n")):
            with open(os.path.join(child, name), "wb") as f:
                f.write(data)
        check = load_check()
        try:
            found = check.binary("pic.png", child), check.binary("plain.md", child), check.binary("pic.png")
        except TypeError as err:
            self.fail("binary() takes no root: %s" % err)
        self.assertEqual(found, (True, False, False), "a picture and a text of the child, and a path this repo lacks")


class ScriptSpans(unittest.TestCase):
    """scan_script's `spans`: the offsets of each comment and string, which ste_lint reads a script's text sinks by."""

    def test_spans_mark_each_comment_and_string(self):
        check = load_check()
        text = ("const u = 'http://x/*'; // don't \"stop\"\n"
                "const t = `a\n // b /* c\n`;\n"
                "/* d \"e\n f */ g(\"h // i\");\n")
        spans = []
        check.scan_script(text, check.JS, spans=spans)
        self.assertEqual([(kind, text[start:end]) for kind, start, end in spans],
                         [("string", "'http://x/*'"), ("comment", "// don't \"stop\""),
                          ("string", "`a\n // b /* c\n`"), ("comment", "/* d \"e\n f */"), ("string", "\"h // i\"")])


def load_check():
    """The check module, loaded from MODULE, so a case reads the real table through the check's own rows()."""
    spec = importlib.util.spec_from_file_location("check_glossary_under_test", MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


if __name__ == "__main__":
    unittest.main()
