"""wfres.py <task id>: each stage of a lane workflow's result, without the plan."""
import json, sys
s = open('/tmp/claude-0/-home-user/29cebc79-fe29-5069-be46-6547e6361bc4/tasks/%s.output' % sys.argv[1]).read()
r = json.loads(s)['result']
for k, v in r.items():
    if k in ('p',) or not isinstance(v, dict):
        if k != 'p': print('#####', k, v)
        continue
    print('#####', k, v.get('head', ''), v.get('verdict', ''), ('BLOCKED ' + v['blocked']) if v.get('blocked') else '')
    for f in ('changes', 'why', 'report'):
        if v.get(f): print(f + ':', v[f])
    for x in v.get('findings') or []: print('-', x.get('blocks'), x.get('gap'), '|', x.get('file'), '|', x.get('problem'), '| FIX:', x.get('fix'))
    for x in v.get('unknown') or []: print('? ', x)
