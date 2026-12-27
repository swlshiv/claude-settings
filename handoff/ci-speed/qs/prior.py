S='/tmp/claude-0/s/536499221305/scratchpad/child-prompts/'
b=open(S+'banchi-brief.md').read()
b="Prior work: #1249 (merged) | #1286 (merged) | #1302 (merged) | claude-settings pull requests 5748, 5752 and 5834 (merged)\n"+b
b=b.replace("Read whether main has a merge queue before you change a trigger. Turning a queue on needs a session on the owner's computer.",
 "Pull request 1249 put the checks on the merge queue, 1286 split them into draft, ready and queue runs, and 1302 replaced the time caps by a hang stop: read all three first, and keep what they decided. A change of the queue itself needs a session on the owner's computer.")
b=b.replace('Anchor each with "$CLAUDE_PROJECT_DIR".','Anchor each with "$CLAUDE_PROJECT_DIR". In compassdc/q_max a worktree hook once got that name unexpanded (its pull requests 23 and 24), so prove one hook from a worktree.')
open(S+'banchi-brief.md','w').write(b)
q=open(S+'q_max-brief.md').read()
q="Prior work: #23 (open) | #24 (merged) | claude-settings pull requests 5748, 5752 and 5834 (merged)\n"+q
open(S+'q_max-brief.md','w').write(q)
