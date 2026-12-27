import re
p='/root/.claude/handoffs/29cebc79-fe29-5069-be46-6547e6361bc4.inbox.md'
s=open(p,encoding='utf-8').read(); parts=re.split(r'(?m)^(?=### )',s)
for i,x in enumerate(parts):
    if x.startswith('### 2026-12-24 15:20'): parts[i]=x.rstrip('\n')+'\n- fb-1520-1 [ruling] -> docs/decisions/public-paths-no-scrub.md (names, paths and lessons of private repos are fine in public; only secrets stay out)\n'
open(p,'w',encoding='utf-8').write(''.join(parts)); print(''.join(parts)[-600:])
