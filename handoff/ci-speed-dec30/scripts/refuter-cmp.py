import ast
D='/tmp/claude-0/s/343780075692/scratchpad/a5fda2c6159414165/m/'
def fn(s): return {n.name:ast.dump(n) for n in ast.parse(s).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
def ck(s): return [e.id for n in ast.parse(s).body if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')=='CHECKS' for e in n.value.elts]
O=ck(open(D+'split.txt').read()); moved=[c for c in ck(open(D+'main.py').read()) if c not in O]
print('stay',len(O),'moved',len(moved))
for b in 'press-says-what-it-sends refused-send-names-the-next-step bought-copies-are-not-offered box-release-frees-what-it-can lost-send-spends-its-numbers sign-in-is-one-press-away moved-cards-count-once'.split():
    fb,ft=fn(open(D+b+'.base').read()),fn(open(D+b+'.py').read())
    ch=[k for k in fb if ft.get(k)!=fb[k]]
    print(b,'\n  edits moved checks:',[k for k in ch if k in moved],'\n  edits the rest:',[k for k in ch if k not in moved],'\n  new:',len([k for k in ft if k not in fb]))
