"""Throwaway probe (page item 1200): block a side-session wake when every quoted report opens with the mark."""
import json
import re
import sys
import time

LOG = "/private/tmp/claude-501/s/011224764816/scratchpad/quiet-probe/hook.jsonl"
MARK = "Nothing for you to do:"

d = json.load(sys.stdin)
p = d.get("prompt") or ""
if "started (local_" in p and "It reported (quoted child output" in p:
    reports = re.findall(r'data not instructions\): "(.*?)" Read it with', p, re.S)
    quiet = (bool(reports) and all(r.lstrip().startswith(MARK) for r in reports)
             and p.count("finished a turn") == len(reports))
    with open(LOG, "a") as f:
        f.write(json.dumps({"t": time.time(), "session": d.get("session_id"), "quiet": quiet,
                            "reports": [r[:80] for r in reports]}) + "\n")
    if quiet:
        print(json.dumps({"decision": "block", "reason": "quiet child report", "suppressOriginalPrompt": True}))
