import json,re,subprocess
import glob,os; T=max(glob.glob('/root/.claude/projects/*/016a46bd-84f6-5941-afda-45a0dea25d05.jsonl'),key=os.path.getsize)
rows={}
def walk(o):
    if isinstance(o,str):
        if '"ccr":{"data":[{"id":"session_' in o:
            i=o.index('{"ccr"')
            try: d,_=json.JSONDecoder().raw_decode(o[i:])
            except ValueError: return
            for r in d['ccr']['data']:
                rows[r['id']]={k:r[k] for k in('id','session_status','status_bucket','title') if k in r}|{'tags':r.get('tags',[])}
    elif isinstance(o,dict):
        for v in o.values(): walk(v)
    elif isinstance(o,list):
        for v in o: walk(v)
for l in open(T,errors='replace'):
    if 'session_status' in l:
        try: walk(json.loads(l))
        except ValueError: pass
d=json.load(open('/tmp/claude-0/s/829467147927/scratchpad/degen/live.json'))
d['sessions']=list(rows.values()); d['landedPulls']=json.load(open('/tmp/claude-0/s/829467147927/scratchpad/degen/landed.json'))
json.dump(d,open('/tmp/claude-0/s/829467147927/scratchpad/degen/live2.json','w'))
print(len(rows),'sessions', sum(r['session_status']!='SESSION_STATUS_ARCHIVED' for r in rows.values()),'not archived',len(d['landedPulls']),'landed')
