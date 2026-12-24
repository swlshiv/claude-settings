import json, subprocess, sys
from datetime import datetime as D
f = lambda s: D.fromisoformat(s.replace('Z', '+00:00'))
for run in sys.argv[1:]:
    J = []
    for p in (1, 2):
        J += json.loads(subprocess.run(['gh', 'api', f'repos/swlshiv/claude-settings/actions/runs/{run}/jobs?per_page=100&page={p}'], capture_output=True, text=True).stdout)['jobs']
    J = [j for j in J if j['completed_at'] and j['conclusion'] != 'skipped']
    t0 = min(f(j['created_at']) for j in J)
    print(run, 'jobs', len(J), 'whole run min', round((max(f(j['completed_at']) for j in J) - t0).total_seconds() / 60, 1))
    for j in sorted(J, key=lambda j: f(j['started_at']) - f(j['completed_at']))[:14]:
        print('  %5.1f  started +%4.1f  %s' % ((f(j['completed_at']) - f(j['started_at'])).total_seconds() / 60, (f(j['started_at']) - t0).total_seconds() / 60, j['name']))
