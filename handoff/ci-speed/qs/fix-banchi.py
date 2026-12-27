p = '/tmp/claude-0/s/536499221305/scratchpad/child-prompts/banchi.md'
s = open(p).read()
i = s.index('\nAdded 22:50 CST Dec 24: ')
note = s[i + 1:].strip().replace('Added 22:50 CST Dec 24: `scripts', 'The picker is slow: `scripts', 1)
s = s[:i].rstrip('\n')
head, last = s.rsplit('\nTell me here, short and plain:', 1)
open(p, 'w').write(head.rstrip('\n') + '\n\n' + note + '\n\nTell me here, short and plain:' + last + '\n')
print(open(p).read()[-900:])
