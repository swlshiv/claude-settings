import subprocess,re
P='skills/compliance-check/probes.md'
def show(n): return subprocess.run(['git','show',':%d:%s'%(n,P)],capture_output=True,text=True).stdout.split('\n')
def key(l):
    c=[x.strip() for x in re.split(r'(?<!\\)\|',l)]
    if len(c)<4: return None
    m=re.search(r'<!-- (\S+?)( n/a)? -->',l)
    return m.group(1) if m else c[1]
base,ours,theirs=[{key(l):l for l in show(n) if l.startswith('|')} for n in (1,2,3)]
s=open(P,encoding='utf-8').read()
def fix(m):
    out=[]
    keys=[key(l) for l in m.group(2).split('\n') if l]
    for k in [key(l) for l in m.group(1).split('\n') if l]:
        if k not in keys: print('only ours:',k, '| in base' if k in base else '| new')
    for k in keys:
        o,t,b=ours.get(k),theirs.get(k),base.get(k)
        if o==b or o is None: out.append(t); print(k,'-> main')
        elif t==b: out.append(o); print(k,'-> lane')
        elif o==t: out.append(o); print(k,'same')
        else: out.append('@@BOTH@@'+k); print(k,'BOTH CHANGED')
    return '\n'.join(out)+'\n'
s=re.sub(r'<<<<<<< HEAD\n(.*?)=======\n(.*?)>>>>>>> origin/main\n',fix,s,flags=re.S)
open(P,'w',encoding='utf-8').write(s)
