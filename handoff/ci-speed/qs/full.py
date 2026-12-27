"""full.py <run>...: one line per queue run: whole run, longest three jobs, and whether the guard suites really ran (a full run)."""
import json, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime as D
f = lambda s: D.fromisoformat(s.replace('Z', '+00:00'))
mins = lambda j: (f(j['completed_at']) - f(j['started_at'])).total_seconds() / 60


def read(run):
    jobs = []
    for p in (1, 2):
        r = subprocess.run(['gh', 'api', f'repos/swlshiv/claude-settings/actions/runs/{run}/jobs?per_page=100&page={p}'], capture_output=True, text=True)
        jobs += json.loads(r.stdout)['jobs']
    jobs = [j for j in jobs if j['completed_at'] and j['conclusion'] != 'skipped']
    t0 = min(f(j['created_at']) for j in jobs)
    whole = (max(f(j['completed_at']) for j in jobs) - t0).total_seconds() / 60
    fam = [mins(j) for j in jobs if 'guard fixtureless' in j['name']]
    win = [mins(j) for j in jobs if j['name'].startswith('Windows: guard fixture suite')]
    top = sorted(jobs, key=mins, reverse=True)[:3]
    full = bool(fam and max(fam) > 3 and win and max(win) > 3)
    return f"{run} {'FULL   ' if full else 'partial'} jobs {len(jobs):3d} whole {whole:5.1f}  " + ' | '.join(f"{mins(j):.1f} {j['name']}" for j in top)


with ThreadPoolExecutor(6) as pool:
    print('\n'.join(pool.map(read, sys.argv[1:])))
