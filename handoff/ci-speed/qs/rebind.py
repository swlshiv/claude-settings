"""Adds to merge/merge.py the `name = _ll.name` line of each name that merge/merge_lane_lint.py binds and merge.py does not rebind."""
import ast

lane = ast.parse(open('merge/merge_lane_lint.py').read())
names = []
for node in lane.body:
    if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
        names.append(node.name)
    elif isinstance(node, ast.Assign):
        names += [t.id for t in node.targets if isinstance(t, ast.Name)]
text = open('merge/merge.py').read()
missing = [n for n in names if n != '_m' and '\n%s = _ll.%s\n' % (n, n) not in text]
anchor = '\nLINT_TREE_FILES = _ll.LINT_TREE_FILES\n'
assert text.count(anchor) == 1
text = text.replace(anchor, '\n' + ''.join('%s = _ll.%s\n' % (n, n) for n in missing) + anchor[1:])
open('merge/merge.py', 'w').write(text)
print(missing)
