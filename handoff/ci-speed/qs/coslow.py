"""coslow.py [n runs]: seconds of each checkout step in the last n completed merge_group runs, split by the job's history depth."""
import json, subprocess, sys, datetime as D, collections, re
n = int(sys.argv[1]) if len(sys.argv) > 1 else 30
R = 'repos/swlshiv/claude-settings/actions/'
def gh(p): return json.loads(subprocess.run(['gh', 'api', p], capture_output=True, text=True, check=True).stdout)
def t(s): return D.datetime.fromisoformat(s.replace('Z', '+00:00'))
wf = subprocess.run(['git', 'show', 'origin/main:.github/workflows/checks.yml'], capture_output=True, text=True, check=True).stdout
deep, name = {}, None
for block in re.split(r'\n(?=  [a-z][\w-]*:\n)', wf.split('\njobs:\n', 1)[1]):
    m = re.search(r'^    name: *"?(.*?)"?$', block, re.M)
    if m:
        c = re.search(r'fetch-depth: *(\d+)', block)
        deep[m[1]] = (c[1] if c else '1') + (' blobless' if 'blob:none' in block else '')
rows = []
runs = [r for p in (1, 2) for r in gh(R + 'runs?event=merge_group&status=completed&per_page=100&page=%d' % p)['workflow_runs'] if r['name'] == 'checks' and r['conclusion'] != 'cancelled'][:n]
for r in runs:
    last = []
    for p in (1, 2):
        for j in gh(R + 'runs/%d/jobs?per_page=100&page=%d' % (r['id'], p))['jobs']:
            if j['conclusion'] in ('success', 'failure') and j.get('completed_at'):
                last.append((j['completed_at'], j['name']))
            for s in j.get('steps') or []:
                if 'actions/checkout' in s['name'] and not s['name'].startswith('Post') and s['conclusion'] == 'success':
                    rows.append((round((t(s['completed_at']) - t(s['started_at'])).total_seconds()), r['id'], j['name'], deep.get(j['name'], '?')))
    print(r['id'], 'last jobs:', [x[1] for x in sorted(last)[-3:]])
by = collections.defaultdict(list)
for x in rows: by[x[3]].append(x[0])
for k, v in by.items():
    v.sort(); print('depth', k, 'n', len(v), 'median', v[len(v)//2], 'p90', v[int(len(v)*.9)], 'max', v[-1], '>120s', sum(1 for a in v if a > 120), '>300s', sum(1 for a in v if a > 300))
for x in sorted(rows, reverse=True)[:25]: print(x)
