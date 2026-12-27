import ast,subprocess,collections,os,sys
R='/home/user/degen'
def git(*a): return subprocess.run(['git','-C',R,*a],capture_output=True,text=True,check=True).stdout
files=[f for f in git('ls-tree','-r','--name-only','origin/main','tests').split('\n') if f.endswith('.py')]
blob=subprocess.run(['git','-C',R,'cat-file','--batch'],input='\n'.join('origin/main:'+f for f in files)+'\n',capture_output=True,text=True).stdout
src={}; pos=0; data=blob.encode()
for f in files:
    nl=data.index(b'\n',pos); size=int(data[pos:nl].split()[-1]); src[f]=data[nl+1:nl+1+size].decode('utf-8','replace'); pos=nl+1+size+1
tests=[f for f in files if os.path.basename(f).startswith('test_')]
H='tests/server/harness.py'
tree=ast.parse(src[H]); top={}
for n in tree.body:
    if isinstance(n,(ast.ClassDef,ast.FunctionDef)): top[n.name]=n
    elif isinstance(n,ast.Assign):
        for t in n.targets:
            if isinstance(t,ast.Name): top[t.name if hasattr(t,'name') else t.id]=n
uses={k:{x.id for x in ast.walk(v) if isinstance(x,ast.Name)}&set(top)-{k} for k,v in top.items()}
mods={}
for k,v in top.items():
    m=set()
    for x in ast.walk(v):
        if isinstance(x,ast.Constant) and isinstance(x.value,str) and x.value.startswith('server.') and ' ' not in x.value: m.add(x.value)
        if isinstance(x,ast.ImportFrom) and (x.module or '').startswith('server'): m.add(x.module)
    mods[k]=m
def close(names):
    seen=set(); todo=list(names)
    while todo:
        n=todo.pop()
        if n in seen or n not in top: continue
        seen.add(n); todo+=uses[n]
    return seen
imp=collections.Counter(); kinds=collections.Counter(); light=[]; nm=collections.Counter()
for f in tests:
    names=set(); star=False
    try: t=ast.parse(src[f])
    except SyntaxError: continue
    alias=set()
    for x in ast.walk(t):
        if isinstance(x,ast.ImportFrom) and (x.module or '').split('.')[-1]=='harness': names|={a.name for a in x.names}
        if isinstance(x,ast.ImportFrom) and any(a.name=='harness' for a in x.names): alias.add('harness')
        if isinstance(x,ast.Import) and any(a.name.split('.')[-1]=='harness' for a in x.names): alias.add('harness')
    if alias:
        names|={x.attr for x in ast.walk(t) if isinstance(x,ast.Attribute) and isinstance(x.value,ast.Name) and x.value.id in('harness','h')}
    if not names and not alias: kinds['no harness']+=1; continue
    c=close(names); m=set().union(*[mods[k] for k in c]) if c else set()
    for n in names: nm[n]+=1
    if 'server.api' in m: kinds['needs server.api through harness']+=1
    elif m: kinds['harness, other server modules only: '+','.join(sorted(m))]+=1
    else: kinds['harness, no server module']+=1; light.append(f)
print(len(tests),'test files'); [print(v,k) for k,v in kinds.most_common()]
print('names used:',nm.most_common(25)); print('harness lines',src[H].count('\n'),'top names',len(top))
print({k:sorted(v) for k,v in mods.items() if v})
