import subprocess,re,sys
R='/home/user/q_max'
files=subprocess.run(['git','-C',R,'ls-files','src','harness','app'],capture_output=True,text=True).stdout.split()
code=re.compile(r"^(src|harness|app)/.*\.(ts|tsx|mts|mjs|js)$"); no=re.compile(r"^harness/tests/|\.(test|spec)\.(mjs|js|ts|tsx|mts)$")
p=[f for f in files if code.search(f) and not no.search(f)]
print(len(p),'product files; sampling every 12th')
from concurrent.futures import ThreadPoolExecutor
def one(f):
    o=subprocess.run(['node','harness/tests-for.mjs',f],cwd=R,capture_output=True,text=True).stdout.splitlines()
    return f,[l for l in o if l.startswith('all:')],sum(1 for l in o if not l.startswith(('all:','computed:')))
with ThreadPoolExecutor(4) as ex: rows=list(ex.map(one,p[::12]))
a=[r for r in rows if r[1]]
print(len(rows),'sampled',len(a),'print an all: line')
for r in a[:6]: print(r[0],r[2],r[1][0][:120])
