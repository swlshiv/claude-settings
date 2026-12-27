S='/tmp/claude-0/s/536499221305/scratchpad/child-prompts/'
R=[("MY WORDS","THE OWNER'S WORDS"),
("needs a session on my computer","needs a session on the owner's computer"),
("a ruling of mine there wins over the skill","an owner ruling there wins over the skill"),
("tell me and wait for my answer","tell your parent session, which asks the owner, and wait for the answer"),
("My ruling of 23:30 CST Dec 13, 2026","The owner's ruling of 23:30 CST Dec 13, 2026"),
("any change of a ruling of mine. Ask me first for those.","any change of an owner ruling. Those need the owner's yes: send the question to your parent session."),
("Tell me here, short and plain: what changed, what it saves or protects, what is left, and what only I can do.",
 "In your chat, short and plain: what changed, what it saves or protects, what is left, and what only the owner can do. When you are done, send the same to your parent session, the CI speed lane of claude-settings: `mail send --to cloud/session_01MVD32QKcn3ygdg22XRABNc --kind inform --body-file <file>`. A gap in the skill or in a shared check goes there too."),
("4. A gap in the skill itself goes to claude-settings triage: `mail send --to repo/swlshiv-claude-settings`.",
 "4. A gap in the skill itself, or in a shared check, goes to your parent session by mail (see REPORT). Change nothing in claude-settings from here."),
("Name a step that runs without a matrix, then list it in `merge.readyChecks`.",
 "The local gate can run none of today's test steps, so add a named step that it can run (no matrix, strategy or needs value in its env or script, in a job with no job-level env: or defaults:), and list that one in `merge.readyChecks`."),
("say what, and mail it to triage","say what, and mail it"),
]
for n in ('banchi','q_max'):
    p=S+n+'-brief.md'; t=open(p).read()
    for a,b in R: t=t.replace(a,b)
    open(p,'w').write(t)
    import re
    print(n,[m for m in re.findall(r'.{25}\b(?:I|me|my|My|mine)\b.{25}',t)])
