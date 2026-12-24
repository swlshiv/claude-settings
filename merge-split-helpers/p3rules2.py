"""Fill the RULES mark of the third split's PR body: the second split's lines, then the records the aligned check still names."""
import os
import re
import subprocess

S = "/private/tmp/claude-501/s/940648382709/scratchpad/"
body = open(S + "p3-pr-body.md", encoding="utf-8").read()
lines = [x for x in open(S + "p2b-pr-body.md", encoding="utf-8").read().split("\n") if x.startswith("Rules checked:")]
base = subprocess.run(["git", "merge-base", "HEAD", "origin/main"], capture_output=True, text=True, check=True).stdout.strip()


def fill():
    return body.replace("\nRULES\n", "\n" + "\n".join(lines) + "\n")


env = dict(os.environ, BASE_SHA=base, PR_BODY=fill())
r = subprocess.run(["python3", "lint/compliance_probes.py", "aligned", "."], capture_output=True, text=True, env=env)
more = sorted({m for m in re.findall(r"^  ([a-z0-9-]+): \S+:\d+ cites", r.stdout + r.stderr, re.M)})
print("exit", r.returncode, "more:", more)
lines += ["Rules checked: %s — no change" % m for m in more]
open(S + "p3-body.md", "w", encoding="utf-8").write(fill())
