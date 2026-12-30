import json,subprocess,re,collections
o=json.load(open('/tmp/claude-0/s/343780075692/scratchpad/logs/draft_slowest.json'))
P=re.compile(r'(PASS|FAIL) (?:python3 |node |bash )?(\S+)[^\n]*?\((\d+(?:\.\d+)?)\s?s\)')
agg=collections.defaultdict(list); rows=[]
for r in o:
    s,name,j=r['top']; osn=name.split('(')[1].split('-')[0]
    log=subprocess.run(['gh','api',f'repos/swlshiv/claude-settings/actions/jobs/{j}/logs'],capture_output=True,text=True).stdout
    m=[(float(x),f) for _,f,x in P.findall(log)]
    if not m: rows.append((r['wall'],osn,s,'?')); continue
    x,f=max(m); agg[(osn,f)].append((x,s,r['wall'])); rows.append((r['wall'],osn,s,f,x,len(m)))
json.dump(rows,open('/tmp/claude-0/s/343780075692/scratchpad/logs/draft_files.json','w'))
for (k,v) in sorted(agg.items(),key=lambda kv:-len(kv[1])): print(len(v),k,'file s',[round(a[0]) for a in v][:8],'job s',[round(a[1]) for a in v][:8])
print([r for r in rows if r[3]=='?'][:12])
