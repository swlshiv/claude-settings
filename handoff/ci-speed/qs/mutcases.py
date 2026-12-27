"""Mutants per named case of the sweep mutation test, by the case's lines. Use: mutcases.py <repo tree>"""
import collections, os, sys
sys.path.insert(0, os.path.join(sys.argv[1], 'janitor')); sys.path.insert(0, os.path.join(sys.argv[1], 'hooks'))
import mutate_sweep as m
rows = next(v for k, v in vars(m).items() if isinstance(v, (list, tuple)) and len(v) > 200)
c = collections.Counter(m.mutation_parts(r)[4] for r in rows)
print(len(rows), 'rows,', len(c), 'cases')
for name, n in c.most_common(14): print(n, name)
