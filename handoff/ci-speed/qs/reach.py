import re,subprocess,collections
R='/home/user/degen/'; Q='/tmp/claude-0/s/536499221305/scratchpad/qs/'
pick=[l.strip() for l in open(Q+'pick-api.txt') if re.search(r'test_.*\.py',l)]
pick=[re.search(r'tests/\S*test_\S*\.py',p).group(0) for p in pick]
c=collections.Counter(); route=0; ex=collections.defaultdict(list)
helpers=subprocess.run(['git','-C',R,'grep','-lE',r'class \w+\((\w+\.)?(HandlerCase|RigCase)','--','tests'],capture_output=True,text=True).stdout.split()
print('files that subclass HandlerCase or RigCase:',len(helpers),'of which helpers:',[h for h in helpers if '/test_' not in h])
for f in pick:
    s=open(R+f).read()
    imps=sorted(set(re.findall(r'(?:from|import) (?:tests\.)?(?:server\.|\.)?(?:tests\.server\.)?(harness|rig|\w*harness\w*|\w*rig\w*|\w*case\w*)\b',s)))
    direct=bool(re.search(r'\bserver\.api\b|from server import .*\bapi\b|import_module\("server\.api"\)',s))
    drives=bool(re.search(r'self\.(exchange|get|post|request|call|send|fetch|put|delete|json|req)\w*\(|request\(',s))
    base=re.findall(r'class \w+\(([\w.]+)\)',s)
    c[('direct api' if direct else 'via helper', 'drives a request' if drives else 'no request call')]+=1
    for b in set(base): ex[b].append(f)
print(len(pick),'picked'); [print(v,k) for k,v in c.most_common()]
print(sorted(((len(v),k) for k,v in ex.items()),reverse=True)[:22])
