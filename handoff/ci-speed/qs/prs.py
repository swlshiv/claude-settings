import json,subprocess
w='/root/.claude/projects/-home-user/29cebc79-fe29-5069-be46-6547e6361bc4/subagents/workflows/wf_6f3e94b8-6e6'
import os,time
for l in open(w+'/journal.jsonl'):
    d=json.loads(l)
    if d.get('type')=='started':
        m=json.load(open(f"{w}/agent-{d['agentId']}.meta.json"))
        if 'review:start' in str(m.get('description')): print(m['description'],int(time.time()-os.path.getmtime(f"{w}/agent-{d['agentId']}.jsonl")),'s since last write')
