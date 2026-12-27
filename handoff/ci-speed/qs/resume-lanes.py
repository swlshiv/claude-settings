"""Adds one line to the prompt of the agent that a restart stopped, in each lane script, so that it goes on from the saved work."""
import re
import subprocess

S = "/tmp/claude-0/s/536499221305/scratchpad/"
R = "/root/.claude/projects/"
W = "/home/user/claude-settings/.claude/worktrees/"


def patch(tree, name):
    """Saves what `tree` holds uncommitted, new files too, as briefs/wip-<name>.patch."""
    subprocess.run(["git", "add", "-N", "."], cwd=W + tree, check=True)
    text = subprocess.run(["git", "diff", "--binary", "HEAD"], cwd=W + tree, check=True, capture_output=True).stdout
    path = S + "briefs/wip-%s.patch" % name
    open(path, "wb").write(text)
    print(path, len(text))
    return path


js = patch("wf_b2e669f7-6c3-2", "builder-js-merge")
rc = patch("wf_904745ba-cc3-2", "ready-checks-at-merge")
STOP = "A container restart stopped an earlier agent on this same task. "
CHECK = "Read that work against the brief, finish what is missing, and run the done-check yourself: nothing it ran is proven."
LANES = [
    (S + "qs/lane-guard-wait-rules.js", "build", STOP + "Its commit is the head of the lane branch now. " + CHECK),
    (S + "qs/lane-guard-remedies.js", "build", STOP + "Its commit is the head of the lane branch now. " + CHECK),
    (S + "qs/lane-builder-js-merge.js", "build", STOP + "Its uncommitted work is " + js + ": apply it with git apply. " + CHECK),
    (S + "qs/lane-ready-checks-at-merge.js", "build", STOP + "Its uncommitted work is " + rc + ": apply it with git apply. " + CHECK),
    (S + "qs/lane-banchi-mutation-runner.js", "tests",
     STOP + "Its commit is the head of origin lane/banchi-mutation-runner: start from that head (git fetch, then git switch --detach "
     "FETCH_HEAD), not from main. It was running the proof on the banchi copy in the scratchpad folder bm. " + CHECK),
    (R + "-home-user--claude-settings--claude-worktrees-wf-9132b40a-78e-2".replace("user--claude", "user-claude")
     + "/29cebc79-fe29-5069-be46-6547e6361bc4/workflows/scripts/queue-speed-2-build-wf_cbb33dff-df4.js", "build",
     STOP + "Its commit is the head of the lane branch now, and it was timing the shards with shardrun.py in the scratchpad. " + CHECK),
    (R + "-home-user-claude-settings--claude-worktrees-start-attaches-mailbox"
     "/29cebc79-fe29-5069-be46-6547e6361bc4/workflows/scripts/fair-gates-wf_9e7ef062-940.js", "build",
     STOP + "Its commits are the head of the lane branch now. " + CHECK),
]
for path, stage, line in LANES:
    text = open(path).read()
    if STOP in text:
        print("already", path)
        continue
    # The prompt of the stage: from `agent(`Task:` to its own line that starts with `Done-check:`.
    head = "const b = await agent(" if stage == "build" else "const t = await agent("
    at = text.index(head)
    done = text.index("\nDone-check:", at)
    assert done < text.index("label:", at), path
    assert "`" not in line and "${" not in line
    open(path, "w").write(text[:done] + "\n" + line + text[done:])
    print("edited", path.rsplit("/", 1)[1], re.search(r"label: '([^']*)'", text[at:]).group(1))
