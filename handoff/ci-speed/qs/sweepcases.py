"""Seconds per sweep case on Windows, from a queue run's three shard logs: from one case's result line to the next. Use: sweepcases.py <run> <mutant tree>"""
import collections, json, os, re, subprocess, sys
from datetime import datetime as T
sys.path[:0] = [os.path.join(sys.argv[2], d) for d in ('janitor', 'hooks')]
import mutate_sweep as m
rows = next(v for k, v in vars(m).items() if isinstance(v, (list, tuple)) and len(v) > 200)
count = collections.Counter(m.mutation_parts(r)[4] for r in rows)
R = 'repos/swlshiv/claude-settings/actions/'
api = lambda p: subprocess.run(['gh', 'api', R + p], capture_output=True).stdout.decode('utf-8-sig')
took = {}
for job in json.loads(api('runs/%s/jobs?per_page=100' % sys.argv[1]))['jobs']:
    if not re.search(r'Windows: janitor sweep \(', job['name']): continue
    last, name = None, None
    for line in api('jobs/%d/logs' % job['id']).splitlines():
        hit = re.match(r'(\S{19})\S*Z (.*)', line)
        if not hit: continue
        at, text = T.fromisoformat(hit.group(1)), hit.group(2)
        case = re.match(r'(test_\w+) \(', text)
        if case: name = case.group(1)
        if name and re.search(r'(\.\.\. |^)(ok|skipped.*|FAIL|ERROR)$', text):
            if last: took[name] = (at - last).total_seconds()
            last, name = at, None
print(len(took), 'cases timed,', round(sum(took.values())), 's')
print('slowest cases (s, faults that run it):')
for name, s in sorted(took.items(), key=lambda x: -x[1])[:16]: print('  %4d %d %s' % (s, count[name], name))
cost = {n: took.get(n, 0) * c for n, c in count.items()}
print('fault runs, summed: %d s; the costliest:' % sum(cost.values()))
for name, s in sorted(cost.items(), key=lambda x: -x[1])[:14]: print('  %4d s = %d x %d s %s' % (s, count[name], took.get(name, 0), name))
