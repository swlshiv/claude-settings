import json, subprocess, sys, re
api=lambda p: subprocess.run(['gh','api','repos/swlshiv/claude-settings/'+p],capture_output=True,text=True).stdout
for run in sys.argv[1:]:
    J=[j for p in (1,2) for j in json.loads(api(f'actions/runs/{run}/jobs?per_page=100&page={p}'))['jobs']]
    print('=====',run)
    for j in J:
        if j['conclusion']=='failure' and j['name']!='all-jobs-passed':
            log=api(f"actions/jobs/{j['id']}/logs")
            fails=sorted({re.sub(r'^\S+ ','',l)[:170] for l in log.splitlines() if re.search(r'^\S+ (FAIL[ :]|ERROR:)',l) and 'verdict' not in l})
            print(' ',j['completed_at'][11:16],j['name']); [print('      ',f) for f in fails[:5]]
