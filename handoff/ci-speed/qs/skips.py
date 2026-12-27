"""skips.py <run> <run>: per job, the 'Ran N tests' and 'skipped=' lines of two runs, where they differ."""
import json, re, subprocess, sys, collections
R='repos/swlshiv/claude-settings/actions/'
def gh(p, raw=False):
    o=subprocess.run(['gh','api',p],capture_output=True,text=True).stdout
    return o if raw else json.loads(o)
def read(run):
    out={}
    for p in (1,2):
        for j in gh(R+'runs/%s/jobs?per_page=100&page=%d'%(run,p))['jobs']:
            if not re.search('scope and test-pick|record tool|CI and lint tool|stale prose|job runner', j['name']): continue
            log=gh(R+'jobs/%d/logs'%j['id'],True)
            out[j['name']]=(sorted(re.findall(r'Ran (\d+) tests? in',log),key=int), sorted(re.findall(r'(?:skipped=|, )(\d+)(?: skipped)?\)?\s*$',log,re.M),key=int), len(re.findall(r'could not fetch|promisor|unable to read',log)))
    return out
a,b=read(sys.argv[1]),read(sys.argv[2])
for k in sorted(a):
    x,y=a[k],b.get(k)
    print(k,'| tests',sum(map(int,x[0])),'/',sum(map(int,y[0])) if y else None,'| skipped',sum(map(int,x[1])),'/',sum(map(int,y[1])) if y else None,'| fetch faults',x[2])
