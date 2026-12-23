"""Throwaway probe, for a branch that never merges: which always-run suites does a record touch? Runs in a CI checkout it may rewrite.
Args: group index, group count. The tree is scrubbed: every record but five is gone, and a junk record stands at each record path and each
hyphenated word that a tracked file which is no Markdown holds. A suite that goes red is run again on the tree as it was."""
import ast
import os
import re
import subprocess
import sys
import time

FOLDERS = ("docs/decisions/", "docs/debts/", "docs/notes/", "docs/plans/")
KEPT = {"docs/decisions/agent-model-cap.md", "docs/decisions/session-tiers.md", "docs/decisions/standing-merge-grant.md",
        "docs/decisions/auto-mode-owner-acts.md", "docs/debts/windows-merge-dead-pid-trees.md"}
JUNK = ("zz junk, no title\t \n\n**What** nothing. See `hooks/nope.py:99999`, decision `zz-none-such`, #999999.\n<!-- rule:zz-anchor -->\n"
        "Kind: nonsense\nHome: nowhere/at-all.txt\nOwner, 99:99 CST Feb 31 2026: \"zz\"\n| a | b |\n|---|\n| 1 | 2 | 3 |\n" + "y" * 900 + "\n```bash\nps aux\n")
index, count = int(sys.argv[1]), int(sys.argv[2])


def git(*args, **kw):
    return subprocess.run(["git", *args], check=True, capture_output=True, **kw).stdout


if os.environ.get("GITHUB_ACTIONS") != "true":
    raise SystemExit("refused: this rewrites the checkout, so it runs only in GitHub Actions")
tree = ast.parse(open("hooks/mutate_guard.py", encoding="utf-8").read())
whole = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "WHOLE_TREE_SUITES")
SKIP = ("hooks/test_guard.py", "hooks/test_guard_beat.py", "merge/", "lint/test_ci_scope.py", "lint/test_windows_split.py", "lint/test_scope_differential.py")
suites = [s for s in whole if not s.startswith(SKIP)]
mine = suites[index::count]
base = git("rev-parse", "HEAD").decode().strip()
tracked = [p for p in git("ls-files", "-z").decode("utf-8").split("\0") if p]
records = [p for p in tracked if p.startswith(FOLDERS) and p.endswith(".md")]
paths, words = set(), set()
for p in tracked:
    if p.endswith(".md"):
        continue
    try:
        with open(p, encoding="utf-8", errors="replace") as handle:
            text = handle.read()
    except OSError:
        continue
    paths.update(re.findall(r"docs/(?:decisions|debts|notes|plans)/[A-Za-z0-9][\w./-]*?\.md\b", text))
    words.update(w for w in re.findall(r"(?<![\w-])[a-z0-9]+(?:-[a-z0-9]+)+(?![\w-])", text) if len(w) < 80)
gone = [p for p in records if p not in KEPT]
for p in gone:
    os.remove(p)
new = {p for p in paths if p not in KEPT and ".." not in p} | {"docs/decisions/%s.md" % w for w in words} - KEPT
new |= {f + n for f in FOLDERS for n in ("zz a name with spaces.md", "zz-it's-quoted.md", "zz-" + "long-" * 20 + "name.md", "zz-empty.md")}
made = 0
for p in sorted(new):
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="") as handle:
            handle.write("" if p.endswith("zz-empty.md") else JUNK)
        made += 1
    except OSError as err:
        print("not made:", p, err)
git("add", "-A", "--", "docs")
git("-c", "user.name=probe", "-c", "user.email=probe@example.invalid", "-c", "commit.gpgsign=false", "commit", "-q", "--no-verify", "-m", "scrubbed records")
scrubbed = git("rev-parse", "HEAD").decode().strip()
print("records gone %d, junk records %d (%d named paths, %d words), group %d of %d: %d suites" % (len(gone), made, len(paths), len(words), index + 1, count, len(mine)), flush=True)


def run(suite):
    start = time.time()
    done = subprocess.run([sys.executable, suite], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    git("checkout", "-q", "--force", "--detach", at)
    git("clean", "-qfd")
    return done.returncode, done.stdout.decode("utf-8", "replace"), time.time() - start


bad = 0
for suite in mine:
    at = scrubbed
    git("checkout", "-q", "--force", "--detach", at)
    code, out, took = run(suite)
    if code == 0:
        print("PROOF ok %s %.0f s" % (suite, took), flush=True)
        continue
    at = base
    git("checkout", "-q", "--force", "--detach", at)
    again, out2, took2 = run(suite)
    word = "RED ONLY WITH THE SCRUB" if again == 0 else "RED WITHOUT IT TOO"
    bad += 1
    print("PROOF %s %s (exit %d, then %d)" % (word, suite, code, again), flush=True)
    print("\n".join("    " + line[:300] for line in out.splitlines()[-45:]), flush=True)
print("PROOF group done, %d red" % bad)
