"""For each top-level function and method, say who changed it since the merge base: ours (combined lane) or theirs (app rows)."""
import ast
import subprocess
import sys

R = '/home/user/claude-settings/.claude/worktrees/compliance-rows-rest'
THEIRS = 'd7e10b50ebc25e69071966a0ebc6d91ad119f991'


def git(*a):
    return subprocess.run(['git', '-C', R, *a], capture_output=True, text=True, check=True).stdout


def defs(text):
    out = {}
    tree = ast.parse(text)
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef,)):
            out[node.name] = ast.get_source_segment(text, node)
        elif isinstance(node, ast.ClassDef):
            for sub in node.body:
                if isinstance(sub, ast.FunctionDef):
                    out[node.name + '.' + sub.name] = ast.get_source_segment(text, sub)
        elif isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            out[node.targets[0].id] = ast.get_source_segment(text, node)
    return out


base = git('merge-base', 'HEAD', THEIRS).strip()
F = 'lint/compliance_probes.py'
b, o, t = (defs(git('show', '%s:%s' % (rev, F))) for rev in (base, 'HEAD', THEIRS))
print('base', base[:10])
for name in sorted(set(b) | set(o) | set(t)):
    bo, bt = b.get(name) != o.get(name), b.get(name) != t.get(name)
    if bo and bt and o.get(name) != t.get(name):
        print('BOTH   ', name, 'ours:', 'gone' if name not in o else 'new' if name not in b else 'changed', '| theirs:', 'gone' if name not in t else 'new' if name not in b else 'changed')
    elif bo and name not in o:
        print('gone in ours, theirs unchanged', name, '-> elsewhere:', git('grep', '-ln', 'def %s\\b\\|^%s = ' % (name.split('.')[-1], name), 'HEAD', '--', 'lint', 'hooks').replace('\n', ' ') if True else '')
    elif bt:
        print('theirs ', name, 'new' if name not in b else 'gone' if name not in t else 'changed')
