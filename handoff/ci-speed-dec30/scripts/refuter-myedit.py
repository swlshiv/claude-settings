# own read copy of the planner's word-level edit; counts tree mismatches by kind
import ast,re,sys,time
ns={'ast':ast}
t=ast.parse(open(D:=sys.argv[1]).read())
want={'_SWAPS','_sites','_replace','_apply'}
exec(compile(ast.Module([n for n in t.body if (isinstance(n,ast.FunctionDef) and n.name in want) or (isinstance(n,ast.Assign) and getattr(n.targets[0],'id','') in want)],[]),'x','exec'),ns)
_sites,_apply,SW=ns['_sites'],ns['_apply'],ns['_SWAPS']
OP={ast.Eq:'==',ast.NotEq:'!=',ast.Lt:'<',ast.GtE:'>=',ast.Gt:'>',ast.LtE:'<=',ast.In:'in',ast.NotIn:'not in',ast.Is:'is',ast.IsNot:'is not'}
S=re.compile(rb'#[^\r\n]*|(?P<op>\bis(?:[\s\\]+not)?\b|\bnot[\s\\]+in\b|\bin\b|[<>=!]=|<|>|\band\b|\bor\b)')
def edit(source,kind,node,index):
    lines=re.findall(rb'[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+$',source.encode()); st=[0]
    for l in lines: st.append(st[-1]+len(l))
    raw=b''.join(lines)
    A=lambda n:st[n.lineno-1]+n.col_offset; Z=lambda n:st[n.end_lineno-1]+n.end_col_offset
    def op(a,b,new):
        m=next(m for m in S.finditer(raw,Z(a),A(b)) if m.group('op')); return m.start('op'),m.end('op'),new
    if kind=='compare':
        v=[node.left]+node.comparators; e=[op(v[index],v[index+1],OP[SW[type(node.ops[index])]])]
    elif kind=='boolop':
        w='or' if isinstance(node.op,ast.And) else 'and'; e=[(A(node),A(node),'(')]
        for i,v in enumerate(node.values):
            if i: e.append(op(node.values[i-1],v,w))
            if isinstance(v,ast.BoolOp): e+=[(A(v),A(v),'('),(Z(v),Z(v),')')]
        e.append((Z(node),Z(node),')'))
    elif kind=='not': e=[(A(node),A(node)+3,'('),(Z(node),Z(node),')')]
    elif kind=='const': e=[(A(node),Z(node),str(not node.value))]
    elif kind=='negate': e=[(A(node.test),A(node.test),'(not ('),(Z(node.test),Z(node.test),'))')]
    elif kind=='retval': e=[(A(node.value),Z(node.value),'None')]
    else: e=[(A(node),Z(node),'pass')]
    e.sort(key=lambda x:x[0]); out=raw
    for a,b,n in reversed(e): out=out[:a]+n.encode()+out[b:]
    return out.decode()
import random
n=0;bad=0;start=time.time()
for f in sys.argv[2:]:
    s=open(f,encoding='utf-8',newline='').read(); N=len(_sites(ast.parse(s)))
    for i in (range(N) if N<=40 else sorted(random.Random(3).sample(range(N),40))):
        if time.time()-start>200: print('time'); break
        tr=ast.parse(s); k,node,ix=_sites(tr)[i]; n+=1; ln=node.lineno
        try:
            x=edit(s,k,node,ix); _apply(tr,k,node,ix); ok=ast.dump(ast.parse(x))==ast.dump(ast.fix_missing_locations(tr)); why='tree'
        except (SyntaxError,StopIteration) as err: ok=False; why=repr(err)[:80]
        if not ok:
            bad+=1
            if bad<15: print('BAD',f,ln,k,why,s.splitlines()[ln-1].strip()[:110])
print(n,'sites',bad,'bad')
