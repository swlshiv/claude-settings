import re,glob,ast,sys,collections
t={}
for f in glob.glob('/tmp/claude-0/s/343780075692/scratchpad/ae2a66d91d417dcb7/l/prod-*.log'):
    for s,n in re.findall(r'T7 \d+/\d+ ([0-9.]+)s (\w+)',open(f,encoding='utf-8',errors='replace').read()): t[n]=float(s)
g='/tmp/claude-0/s/343780075692/scratchpad/ad8edd3984f051096/banchi/harness/tests/t7/'
tot={}
import os
for f in sorted(os.listdir(g)):
    if not f.endswith('.py'):continue
    tr=ast.parse(open(g+f).read())
    for n in tr.body:
        if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')=='CHECKS':
            names=[e.id for e in n.value.elts]; tot[f]=(sum(t.get(x,0) for x in names),len(names),[x for x in names if x not in t])
            if f in('send_markdown.py',):
                for x in names: print('%7.1f %s'%(t.get(x,-1),x))
for f,(s,n,m) in sorted(tot.items(),key=lambda x:-x[1][0]): print('%7.1f %3d %s %s'%(s,n,f,m[:3]))
