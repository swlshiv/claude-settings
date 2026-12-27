"""Per-job minutes of the green merge queue runs, in time buckets: trend.py <pages> [out.json]."""
import collections, datetime, json, statistics, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

REPO = 'repos/swlshiv/claude-settings/'


def api(path):
    for _ in range(3):
        done = subprocess.run(['gh', 'api', REPO + path], capture_output=True, text=True)
        if done.returncode == 0:
            return json.loads(done.stdout)
    return None


def when(text):
    return datetime.datetime.fromisoformat(text.replace('Z', '+00:00'))


runs = []
for page in range(1, int(sys.argv[1]) + 1):
    got = api('actions/runs?event=merge_group&status=success&per_page=30&page=%d' % page)
    runs += [r for r in got['workflow_runs'] if r['name'] == 'checks'] if got else []


def read(run):
    jobs = []
    for page in (1, 2):
        got = api('actions/runs/%d/jobs?per_page=100&page=%d' % (run['id'], page))
        if got is None:
            return None
        jobs += got['jobs']
        if len(got['jobs']) < 100:
            break
    ran = {j['name']: (when(j['completed_at']) - when(j['started_at'])).total_seconds() / 60
           for j in jobs if j['conclusion'] == 'success' and j['started_at'] and j['completed_at']}
    wait = max(((when(j['started_at']) - when(j['created_at'])).total_seconds() / 60 for j in jobs
                if j['conclusion'] == 'success'), default=0)
    return {'id': run['id'], 'at': run['created_at'], 'jobs': ran, 'n': len(ran), 'wait': wait,
            'wall': (when(run['updated_at']) - when(run['created_at'])).total_seconds() / 60}


with ThreadPoolExecutor(4) as pool:
    data = [d for d in pool.map(read, runs) if d]
full = [d for d in data if d['n'] > 60]
print('green queue runs read', len(data), 'full ones (over 60 jobs)', len(full))
if len(sys.argv) > 2:
    json.dump(data, open(sys.argv[2], 'w'))
buckets = collections.defaultdict(list)
for d in full:
    local = when(d['at']) - datetime.timedelta(hours=6)
    buckets[local.strftime('%m-%d ') + '%02d' % (local.hour // 4 * 4)].append(d)
for key in sorted(buckets):
    group = buckets[key]
    longest = [max(d['jobs'].values()) for d in group]
    print('\n%s:00 CST  runs %d  wall median %.1f  longest job median %.1f max %.1f  most wait for a runner median %.1f' % (
        key, len(group), statistics.median(d['wall'] for d in group), statistics.median(longest), max(longest),
        statistics.median(d['wait'] for d in group)))
    names = collections.defaultdict(list)
    for d in group:
        for name, minutes in d['jobs'].items():
            names[name].append(minutes)
    for name, values in sorted(names.items(), key=lambda kv: -statistics.median(kv[1]))[:9]:
        print('   %5.1f  (%.1f to %.1f, %d)  %s' % (statistics.median(values), min(values), max(values), len(values), name))
