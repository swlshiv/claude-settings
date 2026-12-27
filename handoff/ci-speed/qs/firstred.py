import json, subprocess, collections, re
from concurrent.futures import ThreadPoolExecutor
api=lambda p: json.loads(subprocess.run(['gh','api','repos/swlshiv/claude-settings/'+p],capture_output=True,text=True).stdout)
runs=[r for p in (1,2,3) for r in api(f'actions/runs?event=merge_group&status=failure&per_page=20&page={p}')['workflow_runs'] if r['name']=='checks'][:50]
def f(r):
    try: J=[j for p in (1,2) for j in api(f"actions/runs/{r['id']}/jobs?per_page=100&page={p}")['jobs']]
    except Exception: return None
    return [re.sub(r' \(\d+ of \d+\)','',j['name']) for j in sorted(J,key=lambda j:j['completed_at'] or 'z') if j['conclusion']=='failure' and j['name']!='all-jobs-passed']
with ThreadPoolExecutor(8) as ex: R=[x for x in ex.map(f,runs) if x]
print('red runs read',len(R),'of',len(runs),'from',runs[-1]['created_at'],'to',runs[0]['created_at'])
print('any mutation-test job red:',sum(any('guard mutation test' in n for n in x) for x in R))
print('FIRST red'); [print('  ',c,n) for n,c in collections.Counter(x[0] for x in R).most_common(12)]
print('ANY red'); [print('  ',c,n) for n,c in collections.Counter(n for x in R for n in set(x)).most_common(12)]
