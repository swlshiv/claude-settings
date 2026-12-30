import ast,re,sys,random,importlib.util
sys.argv0=sys.argv; import splice
from splice import _sites,_apply
OP={ast.Eq:'==',ast.NotEq:'!=',ast.Lt:'<',ast.GtE:'>=',ast.Gt:'>',ast.LtE:'<=',ast.In:'in',ast.NotIn:'not in',ast.Is:'is',ast.IsNot:'is not'}
SW=splice.ns['_SWAPS']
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
        w='or' if isinstance(node.op,ast.And) else 'and'
        e=[(A(node),A(node),'(')]+[op(a,b,w) for a,b in zip(node.values,node.values[1:])]+[(Z(node),Z(node),')')]
    elif kind=='not': e=[(A(node),A(node)+3,'('),(Z(node),Z(node),')')]
    elif kind=='const': e=[(A(node),Z(node),str(not node.value))]
    elif kind=='negate': e=[(A(node.test),A(node.test),'(not ('),(Z(node.test),Z(node.test),'))')]
    elif kind=='retval': e=[(A(node.value),Z(node.value),'None')]
    else: e=[(A(node),Z(node),'pass')]
    out=raw
    for a,b,n in reversed(e): out=out[:a]+n.encode()+out[b:]
    return out.decode()
if __name__=='__main__':
    from collections import Counter
    n=0; bad=Counter()
    for f in sys.argv[1:]:
        s=open(f,encoding='utf-8',newline='').read(); N=len(_sites(ast.parse(s)))
        for i in (range(N) if N<=60 else sorted(random.Random(2).sample(range(N),60))):
            tr=ast.parse(s); k,node,ix=_sites(tr)[i]; n+=1; ln=node.lineno
            try:
                t=edit(s,k,node,ix); _apply(tr,k,node,ix)
                ok=ast.dump(ast.parse(t))==ast.dump(ast.parse(ast.unparse(ast.fix_missing_locations(tr))))
            except (SyntaxError,StopIteration) as e: ok=False
            if not ok:
                bad[k]+=1
                if sum(bad.values())<12: print('BAD',f,ln,k,s.splitlines()[ln-1].strip()[:90])
    print(n,'sites',dict(bad))
