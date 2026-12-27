p = '/root/.claude/handoffs/29cebc79-fe29-5069-be46-6547e6361bc4.inbox.md'
s = open(p).read()
add = [
    ("Btw you need to spawn the sessions like the one", "- fb-0301-1 [standing] -> docs/decisions/session-messages.md (each session that a session starts attaches the mailbox repository first; narrowed by fb-0302-1)"),
    ("I just helped it fix that one", "- fb-0301-2 [note] -> noted (the owner helped q_max's session attach the mailbox)"),
    ("I think it only needs session mailbox", "- fb-0302-1 [ruling] -> docs/decisions/session-messages.md (the mailbox only, not claude-settings)"),
    ("And lemme know if the setup script", "- fb-0302-2 [question] -> answered in chat (no script or variable can attach a repository; the session does it with add_repo)"),
    ("Also, ik the default is spawning sessions in sonnet", "- fb-0303-1 [ruling] -> .claude/CLAUDE.md (Opus 5.6 at medium with Ultracode for the child clean-up sessions)"),
    ("(for the purposes of this job/request", "- fb-0304-1 [ruling] -> .claude/CLAUDE.md (that grant covers the child clean-up job only)"),
]
for key, line in add:
    at = s.index(key)
    end = s.index('\n```\n', at) + 5
    if line not in s:
        s = s[:end] + line + '\n' + s[end:]
open(p, 'w').write(s)
print(s[s.index('### 2026-12-25 03:01'):][:2600])
