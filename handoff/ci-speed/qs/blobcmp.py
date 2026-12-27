"""blobcmp.py <run>: per job of <run>: the checkout step and each other step, against the median of other recent pull_request `checks` runs."""
import collections, datetime as D, json, statistics as st, subprocess, sys
R = 'repos/swlshiv/claude-settings/actions/'
def gh(p): return json.loads(subprocess.run(['gh', 'api', p], capture_output=True, text=True, check=True).stdout)
def t(s): return D.datetime.fromisoformat(s.replace('Z', '+00:00'))
def steps(run):
    out = {}
    for p in (1, 2):
        for j in gh(R + 'runs/%s/jobs?per_page=100&page=%d' % (run, p))['jobs']:
            if j['conclusion'] not in ('success', 'failure'): continue
            for s in j.get('steps') or []:
                if s['conclusion'] == 'success' and s.get('completed_at') and s.get('started_at'):
                    k = 'CHECKOUT' if 'actions/checkout' in s['name'] and not s['name'].startswith('Post') else s['name']
                    out[(j['name'], k)] = (t(s['completed_at']) - t(s['started_at'])).total_seconds()
            out[(j['name'], 'WHOLE JOB')] = (t(j['completed_at']) - t(j['started_at'])).total_seconds()
    return out
mine = steps(sys.argv[1])
runs = [r for p in (1, 2, 3) for r in gh(R + 'workflows/checks.yml/runs?event=pull_request&status=success&per_page=30&page=%d' % p)['workflow_runs'] if str(r['id']) != sys.argv[1]][:24]
base = collections.defaultdict(list)
for r in runs:
    for k, v in steps(r['id']).items(): base[k].append(v)
print('compared with', len(runs), 'runs,', runs[-1]['created_at'], 'to', runs[0]['created_at'])
jobs = sorted({j for j, k in mine if k == 'CHECKOUT'})
print('%-52s %18s %20s' % ('job', 'checkout now/was', 'whole job now/was'))
a = b = 0
for j in jobs:
    c, w = mine[(j, 'CHECKOUT')], mine[(j, 'WHOLE JOB')]
    bc, bw = base.get((j, 'CHECKOUT')), base.get((j, 'WHOLE JOB'))
    if not bc: print('%-52s %6d / none' % (j, c)); continue
    a += c; b += st.median(bc)
    print('%-52s %6d /%6d (n%2d) %6d /%6d' % (j[:52], c, st.median(bc), len(bc), w, st.median(bw)))
print('checkouts in sum: now %d s, was %d s' % (a, b))
print('steps 15 s or more slower than the median:')
for (j, k), v in sorted(mine.items(), key=lambda x: -x[1]):
    if k in ('CHECKOUT', 'WHOLE JOB') or k.startswith('Wait for'): continue
    m = base.get((j, k))
    if m and v - st.median(m) >= 15: print('  %-40s %-62s %5d /%5d (n%d, max %d)' % (j[:40], k[:62], v, st.median(m), len(m), max(m)))
