# Merge-commit part: run from the repo root inside `git merge --no-commit origin/main`.
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from conf import hunks, resolve
for path in ("docs/decisions/agent-model-cap.md", "GLOSSARY.md", "agents/reviewer.md"):
    resolve(path, ["theirs"] * sum(1 for p in hunks(path) if p[0] == "h"))
def both_changes(ours, theirs):
    return [theirs[0].replace("autoCompactWindow: 300000", "autoCompactWindow: 550000")] + theirs[1:]
resolve("agents/design-reviewer.md", [both_changes])
