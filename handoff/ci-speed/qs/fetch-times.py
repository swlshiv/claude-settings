"""How long the git fetch of actions/checkout takes, per job: fetch-times.py <run id>...
The fetch prints nothing until it ends, so its whole time bounds its longest silent stretch from above."""
import datetime, json, re, statistics, subprocess, sys, collections
from concurrent.futures import ThreadPoolExecutor

REPO = 'repos/swlshiv/claude-settings/'


def gh(path):
    for _ in range(3):
        done = subprocess.run(['gh', 'api', REPO + path], capture_output=True)
        if done.returncode == 0:
            return done.stdout.decode('utf-8', 'replace')
    return ''


def when(text):
    return datetime.datetime.fromisoformat(text[:19] + '.' + text[20:26] + '+00:00')


jobs = []
for run in sys.argv[1:]:
    for page in (1, 2):
        got = json.loads(gh('actions/runs/%s/jobs?per_page=100&page=%d' % (run, page)) or '{"jobs": []}')['jobs']
        jobs += [j for j in got if j['conclusion'] in ('success', 'failure')]
        if len(got) < 100:
            break


def read(job):
    lines = gh('actions/jobs/%d/logs' % job['id']).splitlines()
    out = []
    for at, line in enumerate(lines):
        if '[command]' in line and re.search(r'git(\.exe)?"? .*\bfetch\b', line) and at + 1 < len(lines):
            stamps = [l for l in lines[at + 1:at + 2] if re.match(r'\d{4}-\d\d-\d\dT', l)]
            if stamps:
                deep = 'all' if '+refs/heads/*' in line else 'one'
                out.append((( when(stamps[0]) - when(line)).total_seconds(), deep, job['name']))
        if 'before trying again' in line or 'Operation too slow' in line:
            out.append((-1, 'retry', job['name'] + ': ' + line[29:160]))
    return out


with ThreadPoolExecutor(6) as pool:
    found = [f for got in pool.map(read, jobs) for f in got]
times = [f for f in found if f[0] >= 0]
print('jobs', len(jobs), 'fetches', len(times), 'retries seen', len(found) - len(times))
for kind in ('all', 'one'):
    values = sorted(f[0] for f in times if f[1] == kind)
    if values:
        print(kind, 'n', len(values), 'median %.1f' % statistics.median(values), 'p95 %.1f' % values[int(len(values) * .95)], 'max %.1f' % values[-1])
for value, kind, name in sorted(times, reverse=True)[:10]:
    print('  %.1f s %s %s' % (value, kind, name))
for value, kind, name in [f for f in found if f[0] < 0][:10]:
    print('  retry:', name)
