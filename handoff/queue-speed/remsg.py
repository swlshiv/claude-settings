"""remsg.py <branch> <base>: rebuild the branch's own commits with the same trees, dropping the extra co-author line.
Prints the new head. Moves the branch only when each tree is unchanged. The old head stays in the worktrees and the reflog."""
import os
import subprocess
import sys


def git(*a, inp=None, env=None):
    r = subprocess.run(['git', '-C', '/home/user/claude-settings', *a], input=inp, capture_output=True, text=True,
                       env=dict(os.environ, **(env or {})))
    if r.returncode:
        raise SystemExit(r.stderr)
    return r.stdout.strip()


branch, base = sys.argv[1:3]
old_head = git('rev-parse', branch)
seen = {}
for old in git('rev-list', '--reverse', f'{base}..{old_head}').split():
    parents = git('show', '-s', '--format=%P', old).split()
    msg = git('show', '-s', '--format=%B', old)
    lines = [x for x in msg.splitlines() if not x.startswith('Co-Authored-By: Claude Sonnet')]
    msg = '\n'.join(lines) + '\n'
    if 'Co-Authored-By: Claude Opus' not in msg:
        msg = msg.replace('Claude-Session:', 'Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>\nClaude-Session:')
    for o, n in seen.items():
        for k in (40, 12, 11, 10):
            msg = msg.replace(o[:k], n[:k])
    a = git('show', '-s', '--format=%an%n%ae%n%aI%n%cn%n%ce%n%cI', old).split('\n')
    env = dict(zip(('GIT_AUTHOR_NAME', 'GIT_AUTHOR_EMAIL', 'GIT_AUTHOR_DATE', 'GIT_COMMITTER_NAME', 'GIT_COMMITTER_EMAIL', 'GIT_COMMITTER_DATE'), a))
    args = []
    for p in parents:
        args += ['-p', seen.get(p, p)]
    seen[old] = git('commit-tree', old + '^{tree}', *args, inp=msg, env=env)
new = seen[old_head]
assert git('rev-parse', new + '^{tree}') == git('rev-parse', old_head + '^{tree}')
git('update-ref', 'refs/heads/' + branch, new, old_head)
for o, n in seen.items():
    print(o[:12], '->', n)
