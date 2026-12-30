import json,subprocess,collections,datetime as d
def g(p):
    r=subprocess.run(['gh','api',p],capture_output=True,text=True); return json.loads(r.stdout)
T=lambda s:d.datetime.fromisoformat(s.replace('Z','+00:00'))
runs=[]
for pg in (1,2):
    runs+=[r for r in g(f'repos/swlshiv/claude-settings/actions/workflows/lane-touched-tests.yml/runs?per_page=60&status=success&page={pg}')['workflow_runs']]
out=[]
for r in runs[:70]:
    js=[j for j in g(f"repos/swlshiv/claude-settings/actions/runs/{r['id']}/jobs?per_page=100")['jobs'] if j['name'].startswith('run') and j['conclusion']=='success']
    if not js: continue
    s=sorted(((T(j['completed_at'])-T(j['started_at'])).total_seconds(),j['name'],j['id']) for j in js)
    out.append(dict(run=r['id'],branch=r['head_branch'],wall=(T(r['updated_at'])-T(r['run_started_at'])).total_seconds(),top=s[-1],next=s[-2] if len(s)>1 else None))
json.dump(out,open('/tmp/claude-0/s/343780075692/scratchpad/logs/draft_slowest.json','w'))
w=sorted(o['wall']/60 for o in out); print(len(w),'runs; median',w[len(w)//2],'p80',w[int(len(w)*.8)],'max',w[-1])
print(collections.Counter(o['top'][1].split(',')[0] for o in out))
for o in sorted(out,key=lambda o:-o['wall'])[:25]: print(round(o['wall']/60,1),o['branch'][:40],o['top'],o['next'][:2] if o['next'] else None)
