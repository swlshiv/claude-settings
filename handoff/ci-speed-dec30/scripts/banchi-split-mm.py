import ast,subprocess,sys
def fn(s): return {n.name:ast.dump(n) for n in ast.parse(s).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
base=fn(open('base.py').read()); ours=open('w3/harness/tests/t7/send_markdown.py').read(); O=fn(ours)
for b in ('press-says-what-it-sends','refused-send-names-the-next-step'):
    th=subprocess.check_output(['git','-C','banchi','show','origin/%s:harness/tests/t7/send_markdown.py'%b],text=True); open('th.py','w').write(th); open('ours.py','w').write(ours)
    r=subprocess.run(['git','merge-file','-p','ours.py','base.py','th.py'],capture_output=True,text=True); print(b,'conflicts',r.returncode)
    if r.returncode: continue
    T,M=fn(th),fn(r.stdout); print(' branch edits a moved check:',[k for k in base if k not in O and T.get(k)!=base[k]],' lost:',[k for k in T if (k in O or k not in base) and M.get(k)!=T[k]],' resurrected:',[k for k in M if k not in O and k in base])
