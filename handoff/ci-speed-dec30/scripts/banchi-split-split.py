import ast,sys,os,re,builtins
D='/tmp/claude-0/s/343780075692/scratchpad/ad8edd3984f051096/'
R=sys.argv[1]  # target checkout
P=R+'/harness/tests/t7/'
src=open(D+'banchi/harness/tests/t7/send_markdown.py').read(); L=src.splitlines(True); T=ast.parse(src)
checks=[e.id for n in T.body if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')=='CHECKS' for e in n.value.elts]
exec(open(D+'times.py').read().split("g='/tmp")[0])
snap=[c for c in checks if c.startswith('check_send_snapshot')]+['check_send_one_rise']
G={
 'take_off_mutants':['check_master_take_off_mutants'],
 'take_off':['check_send_take_outstanding','check_master_take_off','check_master_owed','check_take_off_failure_words','check_send_sold_since','check_send_sold_after_check'],
 'send_snapshot':snap,
 'auto_hold':[c for c in checks if 'auto_hold' in c]+['check_send_take_back_commit_fails'],
 'send_review':['check_send_hazards','check_send_review_r4','check_send_review_r7','check_send_review_r8','check_markdown_says_what_it_sent']+[c for c in checks if 'live_moved' in c],
 'send_press':['check_send_store_backed_runs','check_send_store_backed_follows_cards','check_send_skips_gone_card','check_send_skips_departed_copy','check_send_skips_copy_departed_after_file','check_send_refuses_file_ahead','check_file_ahead_names_send_dir','check_send_press'],
}
G={k:[c for c in checks if c in v] for k,v in G.items()}
moved=[c for v in G.values() for c in v]; assert len(moved)==len(set(moved))
for k,v in G.items(): print('%-18s %3d checks %6.1f s'%(k,len(v),sum(t[c] for c in v)))
rest=[c for c in checks if c not in moved]; print('%-18s %3d checks %6.1f s'%('send_markdown',len(rest),sum(t[c] for c in rest)))
defs={}; imps={}
for n in T.body:
    if isinstance(n,(ast.Import,ast.ImportFrom)):
        for a in n.names: imps[a.asname or a.name.split('.')[0]]=(n,a)
    elif isinstance(n,(ast.FunctionDef,ast.ClassDef)): defs[n.name]=n
    elif isinstance(n,(ast.Assign,ast.AnnAssign)):
        for x in ast.walk(n):
            if isinstance(x,ast.Name) and isinstance(x.ctx,ast.Store): defs[x.id]=n
def names(n): return {x.id for x in ast.walk(n) if isinstance(x,ast.Name)}
drop=set()
def span(n): return min([n.lineno]+[d.lineno for d in n.decorator_list]),n.end_lineno
home={c:k for k,v in G.items() for c in v}
for k,v in G.items():
    use=set().union(*(names(defs[c]) for c in v))-set(v)
    helpers=sorted(x for x in use if x in defs and x not in home)
    cross={}
    for x in use:
        if x in home: cross.setdefault(home[x],[]).append(x)
    im=[x for x in use if x in imps]
    lines=[]
    for x in sorted(im):
        n,a=imps[x]; 
        lines.append(('import '+a.name if isinstance(n,ast.Import) else 'from %s import %s'%(n.module,a.name))+(' as '+a.asname if a.asname else ''))
    out='"""T7 group."""\n\nfrom __future__ import annotations\n\n'+'\n'.join(sorted(set(lines)|{'from harness.tests import Checks'}))+'\n'
    if helpers: out+='from harness.tests.t7.send_markdown import (\n'+''.join('    %s,\n'%h for h in helpers)+')\n'
    for m,xs in cross.items(): out+='from harness.tests.t7.%s import %s\n'%(m,', '.join(sorted(xs)))
    for c in v:
        a,b=span(defs[c]); out+='\n\n'+''.join(L[a-1:b])
    out+='\n\nCHECKS = (\n'+''.join('    %s,\n'%c for c in v)+')\n'
    if os.path.isdir(P): open(P+k+'.py','w').write(out)
    print(k,'helpers',len(helpers),'cross',cross)
rem=set()
for c in moved:
    a,b=span(defs[c])
    rem|=set(range(a,b+1))
    j=b+1
    while j<=len(L) and not L[j-1].strip(): rem.add(j); j+=1
    # a comment block right above the check stays unless attached
    if L[a-2].strip().startswith('#'): print('comment above',c,L[a-2][:80])
cn=[n for n in T.body if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')=='CHECKS'][0]
for e in cn.value.elts:
    if e.id in home: rem.add(e.lineno)
new=''.join(l for i,l in enumerate(L,1) if i not in rem)
open(P+'send_markdown.py','w').write(new)
print('remaining lines',new.count('\n'))
U=set().union(*(names(n) for n in ast.parse(new).body))
print('unused imports in rest',sorted(x for x in imps if x not in U and x!='annotations'))
