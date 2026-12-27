"""Parse each yaml block of the skill files, and run section 3a's detect script on a real merge commit."""
import os, re, subprocess, tempfile, textwrap
import yaml
FILES = ["skills/ci-hygiene/snippets.md", "skills/ci-hygiene/platforms.md"]
bad = 0
blocks = 0
for f in FILES:
    text = open(f).read()
    for m in re.finditer(r"(?ms)^( *)```yaml\n(.*?)^\1```", text):
        body = textwrap.dedent(m.group(2))
        body = re.sub(r"<(full[^>]*|the version[^>]*|REPLAY[^>]*|version|digest)>", "X", body)
        blocks += 1
        try:
            yaml.safe_load(body)
        except yaml.YAMLError as e:
            bad += 1
            print("BAD", f, text[:m.start()].count("\n") + 1, str(e)[:200])
print("yaml blocks", blocks, "bad", bad)

text = open(FILES[0]).read()
sec = text[text.index("## 3a."):text.index("## 3b.")]
wf = yaml.safe_load(re.sub(r"<full-sha>", "X", re.search(r"(?s)```yaml\n(.*?)```", sec).group(1)))
run = [s for s in wf["jobs"]["detect"]["steps"] if s.get("id") == "d"][0]["run"]


def git(d, *a):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", d, *a], check=True, capture_output=True, text=True).stdout.strip()


def case(name, change, event, want, queue_base=None):
    with tempfile.TemporaryDirectory() as d:
        git(d, "init", "-q", "-b", "main")
        os.makedirs(d + "/src"); os.makedirs(d + "/docs")
        open(d + "/src/a.py", "w").write("x = 1\n" * 20); open(d + "/docs/r.md", "w").write("r\n"); [open(d + "/src/k%d.py" % i, "w").write("k%d\n" % i) for i in range(3)]
        git(d, "add", "-A"); git(d, "commit", "-qm", "base")
        git(d, "switch", "-qc", "pr"); change(d); git(d, "add", "-A"); git(d, "commit", "-qm", "pr")
        git(d, "switch", "-q", "main"); open(d + "/src/b.py", "w").write("moved base\n"); git(d, "add", "-A"); git(d, "commit", "-qm", "main moved")
        base = git(d, "rev-parse", "HEAD")
        git(d, "merge", "-q", "--no-ff", "-m", "merge", "pr")
        out = d + "/.git/out"
        env = dict(os.environ, EVENT=event, QUEUE_BASE=base if queue_base is None else queue_base, GITHUB_OUTPUT=out)
        r = subprocess.run(["bash", "-e", "-c", run], cwd=d, env=env, capture_output=True, text=True)
        got = open(out).read().strip() if os.path.exists(out) else "none"
        print("ok " if got == "slow=" + want and r.returncode == 0 else "FAIL", name, got, r.returncode, r.stderr[:120])


docs = lambda d: open(d + "/docs/r.md", "a").write("more\n")
move = lambda d: os.rename(d + "/src/a.py", d + "/docs/a.py")
def accent(d):
    open(d + "/src/\u00e9.py", "w").write("x\n")


case("docs only, base moved in src", docs, "pull_request", "false")
case("file moved out of src", move, "pull_request", "true")
case("non-ASCII path in src", accent, "pull_request", "true")
case("queue run, docs only", docs, "merge_group", "false")
case("queue run, unreadable base", docs, "merge_group", "true", "0" * 40)
case("schedule", docs, "schedule", "true")
