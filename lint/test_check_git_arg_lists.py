#!/usr/bin/env python3
"""Cases for lint/check_git_arg_lists.py: a git revision read may not take a list of unknown length as arguments.

    python3 lint/test_check_git_arg_lists.py

Each case feeds source text to `scan_source`, so no git runs. The last case runs the check over this repo: a clean tree is
the claim of decision shared-savings-every-surface, ruling 1c. Standard library only.
"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_git_arg_lists as check  # noqa: E402  the check under test
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)

RUN_DIR = _test_temp.run_folder()


def sites(text):
    return [source for _line, source in check.scan_source(text)]


class FlaggedCase(unittest.TestCase):
    def test_a_spread_revision_list_in_a_git_helper_call_is_flagged(self):
        # Catches: one id per head named as an argument of `rev-list`, the shape that broke git on a 7,541-ref clone.
        self.assertEqual(sites('def f(heads):\n    return _git(root, "rev-list", "-n", "1", *heads)\n'), ["*heads"])

    def test_a_concatenated_list_after_a_git_argv_is_flagged(self):
        # Catches: the prior-work search's own form, `["git", "log"] + heads + extra`.
        self.assertEqual(sites('def f(heads, extra):\n    return run(["git", "log"] + heads + extra)\n'), ["+ heads, + extra"])

    def test_a_spread_inside_the_argv_list_is_flagged(self):
        self.assertEqual(sites('def f(tips):\n    return run(["git", "rev-list", *tips])\n'), ["*tips"])


class ListArgumentCase(unittest.TestCase):
    def test_a_spread_inside_a_list_passed_to_a_git_helper_is_flagged(self):
        # Catches: the verb and the spread both inside one list argument, `_run_git(root, ["log", *heads])`, which a scan of the
        # call's own arguments misses.
        self.assertEqual(sites('def f(heads):\n    return _run_git(root, ["log", *heads])\n'), ["*heads"])

    def test_a_concatenated_list_passed_to_a_git_helper_is_flagged(self):
        self.assertEqual(sites('def f(heads):\n    return _git(root, ["rev-list"] + heads)\n'), ["+ heads"])

    def test_a_path_list_after_dashes_inside_the_argv_list_is_not_flagged(self):
        self.assertEqual(sites('def f(paths):\n    return run(["git", "log", "--", *paths])\n'), [])

    def test_a_bounded_text_inside_a_string_does_not_clear_the_call(self):
        # Catches: a `# bounded:` held by a string on the call's line standing in for a comment.
        text = 'def f(heads):\n    return _git(root, "log", *heads, note="# bounded: this is only text")\n'
        self.assertEqual(sites(text), ["*heads"])


class AllowedCase(unittest.TestCase):
    def test_a_bounded_comment_with_a_reason_clears_the_call(self):
        text = 'def f(heads):\n    return _git(root, "log", *heads)  # bounded: heads is one range and one exclude\n'
        self.assertEqual(sites(text), [])

    def test_a_bounded_comment_with_no_reason_does_not_clear_it(self):
        self.assertEqual(sites('def f(heads):\n    return _git(root, "log", *heads)  # bounded:\n'), ["*heads"])

    def test_a_comment_on_any_line_of_a_multiline_call_clears_it(self):
        text = 'def f(heads):\n    return _git(root, "log",\n                *heads)  # bounded: two refs by construction\n'
        self.assertEqual(sites(text), [])

    def test_a_wrapper_that_forwards_its_own_varargs_is_not_flagged(self):
        self.assertEqual(sites('def git(root, *args):\n    return run(["git", "-C", root, "log", *args])\n'), [])

    def test_a_fixed_flag_set_is_not_flagged(self):
        self.assertEqual(sites('def f(prune):\n    return _git(root, "log", *(("--x",) if prune else ()))\n'), [])

    def test_a_spread_module_constant_is_not_flagged(self):
        # Catches: a false alarm on `*FLAGS`, an ALL-CAPS module constant: it is fixed at import and cannot grow with a repo.
        self.assertEqual(sites('def f():\n    return _git(root, "log", *FLAGS)\n'), [])

    def test_a_path_list_after_dashes_is_not_flagged(self):
        self.assertEqual(sites('def f(paths):\n    return _git(root, "log", "--", *paths)\n'), [])

    def test_a_verb_that_takes_paths_not_revisions_is_not_flagged(self):
        self.assertEqual(sites('def f(files):\n    return _git(root, "add", *files)\n'), [])

    def test_the_stdin_form_is_not_flagged(self):
        self.assertEqual(sites('def f(heads):\n    return _git(root, "rev-list", "--stdin", stdin=rev_input(heads))\n'), [])


class ExtensionlessScriptCase(unittest.TestCase):
    """An extensionless file in bin/ is a script, and a python one holds the same git calls as a .py file. Each case builds a
    fixture tree under the run folder and runs `problems` over it."""
    SPREAD = 'def f(heads):\n    return _git(root, "rev-list", "-n", "1", *heads)\n'
    count = 0

    def problems_for(self, files):
        type(self).count += 1
        root = os.path.join(RUN_DIR, "tree-%d" % self.count)
        for rel, text in files.items():
            path = os.path.join(root, *rel.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(text)
        return check.problems(root)

    def test_a_python_script_in_bin_with_a_spread_list_is_flagged(self):
        found = self.problems_for({"bin/tool": "#!/usr/bin/env python3\n" + self.SPREAD})
        self.assertEqual(len(found), 1, found)
        self.assertIn("bin/tool:", found[0])
        self.assertIn("*heads", found[0])

    def test_a_bounded_mark_with_a_reason_clears_a_python_script_in_bin(self):
        text = "#!/usr/bin/env python3\n" + self.SPREAD.replace("*heads)", "*heads)  # bounded: at most nine heads here")
        self.assertEqual(self.problems_for({"bin/tool": text}), [])

    def test_a_script_in_bin_with_another_shebang_is_not_read(self):
        # Scope first: the control file reads, so the empty result below is the shebang's doing and not a folder that is skipped.
        found = self.problems_for({"bin/py": "#!/usr/bin/env python3\n" + self.SPREAD, "bin/sh": "#!/bin/sh\n" + self.SPREAD})
        self.assertEqual([f.split(":")[0] for f in found], ["bin/py"])

    def test_an_extensionless_python_script_outside_bin_is_not_read(self):
        found = self.problems_for({"hooks/tool": "#!/usr/bin/env python3\n" + self.SPREAD, "hooks/tool.py": self.SPREAD})
        self.assertEqual([f.split(":")[0] for f in found], ["hooks/tool.py"])

    def test_a_py_file_in_bin_is_still_read(self):  # control: the .py form is unchanged
        found = self.problems_for({"bin/tool.py": self.SPREAD})
        self.assertEqual([f.split(":")[0] for f in found], ["bin/tool.py"])


class RepoCase(unittest.TestCase):
    def test_this_repo_is_clean(self):
        self.assertEqual(check.problems(os.path.dirname(HERE)), [])

    def test_a_file_that_does_not_parse_is_red_not_green(self):
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "hooks"))
            with open(os.path.join(root, "hooks", "broken.py"), "w", encoding="utf-8") as handle:
                handle.write("def (:\n")
            found = check.problems(root)
        self.assertEqual(len(found), 1)
        self.assertIn("cannot be read", found[0])


if __name__ == "__main__":
    unittest.main()
