#!/bin/sh
# Adds the case for binary(rel, root), shows it red on the file of 07aeadb5a3, puts the lane's file back, and runs the whole suite.
cd /home/user/claude-settings/.claude/worktrees/compliance-rows-rest || exit 9
O=/tmp/claude-0/s/536499221305/scratchpad/qs
python3 - <<'E'
p = 'lint/test_check_glossary.py'
s = open(p).read()
old = '''        self.assertIn("docs/debts/nul.md:1", out, "the NUL file's line was not read\\n" + out)

'''
new = old + '''    def test_binary_reads_the_file_under_the_root_it_gets(self):
        """A probe asks about a file of a child repo, so the same path in this repo must not answer."""
        child = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, child, ignore_errors=True)
        for name, data in (("pic.png", b"\\x89PNG\\x00\\x1a"), ("plain.md", b"plain\\n")):
            with open(os.path.join(child, name), "wb") as f:
                f.write(data)
        check = load_check()
        try:
            found = check.binary("pic.png", child), check.binary("plain.md", child), check.binary("pic.png")
        except TypeError as err:
            self.fail("binary() takes no root: %s" % err)
        self.assertEqual(found, (True, False, False), "a picture and a text of the child, and a path this repo lacks")

'''
assert s.count(old) == 1
open(p, 'w').write(s.replace(old, new))
E
T=UncommittedTests.test_binary_reads_the_file_under_the_root_it_gets
cp lint/check_glossary.py $O/check_glossary.keep
git show 07aeadb5a3:lint/check_glossary.py > lint/check_glossary.py
python3 lint/test_check_glossary.py $T > $O/glos-red.txt 2>&1; echo "old file: exit $?"
grep -E "^(FAIL|AssertionError|FAILED|Ran)" $O/glos-red.txt | cut -c1-240
cp $O/check_glossary.keep lint/check_glossary.py
python3 lint/test_check_glossary.py > $O/glos-green.txt 2>&1; echo "whole suite, lane's file: exit $?"
grep -E "^(FAIL|FAILED|Ran|OK)" $O/glos-green.txt | cut -c1-200
git status --short
