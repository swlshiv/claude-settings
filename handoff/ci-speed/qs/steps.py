import json, subprocess, sys
from datetime import datetime
f=lambda t: datetime.fromisoformat(t.replace('Z','+00:00'))
run, pat = sys.argv[1], sys.argv[2:]
for p in (1,2):
    d=json.loads(subprocess.run(['gh','api',f'repos/swlshiv/claude-settings/actions/runs/{run}/jobs?per_page=100&page={p}'],capture_output=True,text=True).stdout)
    for j in d['jobs']:
        if j['conclusion']=='skipped' or not any(x in j['name'] for x in pat): continue
        print('%-46s %5.1f min' % (j['name'], (f(j['completed_at'])-f(j['started_at'])).total_seconds()/60))
        for s in j['steps']:
            if s['conclusion']=='success' and s.get('started_at') and s.get('completed_at'):
                t=(f(s['completed_at'])-f(s['started_at'])).total_seconds()
                if t>=40: print('      %5.0f s  %s' % (t, s['name']))
