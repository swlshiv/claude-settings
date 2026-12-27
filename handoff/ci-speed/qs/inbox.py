import re
p = '/root/.claude/handoffs/29cebc79-fe29-5069-be46-6547e6361bc4.inbox.md'
s = open(p, encoding='utf-8').read()
s = s.replace('- fb-1516-1 [note] -> noted (two-way review of ci-hygiene against our code: workflow running)\n', '')
parts = re.split(r'(?m)^(?=### )', s)
add = {'15:16': '- fb-1516-1 [note] -> noted (two-way review of ci-hygiene against our code: workflow running)\n',
       '15:18': '- fb-1518-1 [note] -> noted (explain queue, draft, ready, merge, after-merge and local checks; add Mac, screenshot, browser and package needs)\n'
                '- fb-1518-2 [question] -> answered (does or should ci-hygiene cover containers)\n',
       '15:19': '- fb-1519-1 [note] -> noted (focus on q_max, ios-adblock, degen, banchi, mailaudit and home)\n'}
for i, part in enumerate(parts):
    for t, items in add.items():
        if part.startswith('### 2026-12-24 ' + t):
            parts[i] = part.rstrip('\n') + '\n' + items
open(p, 'w', encoding='utf-8').write(''.join(parts))
print(''.join(parts)[-1500:])
