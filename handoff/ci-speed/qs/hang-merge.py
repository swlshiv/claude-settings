import subprocess,difflib,re,sys
P='docs/decisions/hang-stop.md'
g=lambda s:subprocess.run(['git','show',f':{s}:{P}'],capture_output=True,text=True,check=True).stdout.splitlines()
b,o,t=g(1),g(2),g(3)
def pick(ls,start):
    r=[l for l in ls if l.startswith(start)]; assert len(r)==1,(start,len(r)); return r[0]
def words(a,c):
    a,c=re.findall(r'\S+\s*',a),re.findall(r'\S+\s*',c)
    for op,i,j,k,l in difflib.SequenceMatcher(None,a,c,autojunk=False).get_opcodes():
        if op!='equal': print('  ',op,'|',''.join(a[i:j]),'=>',''.join(c[k:l]))
for s in ('- Scope: every CI run step','- A child repo has no `bin/hang-shell`'):
    print(s); print(' ours'); words(pick(b,s),pick(o,s)); print(' theirs'); words(pick(b,s),pick(t,s))
print([l[:60] for l in b if 'transfer in CI' in l], pick(b,'- A stalled')==pick(o,'- A stalled'))
