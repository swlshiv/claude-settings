"""Names a module's functions read as globals that the module never defines: undef.py <file>..."""
import builtins
import symtable
import sys

for path in sys.argv[1:]:
    top = symtable.symtable(open(path).read(), path, 'exec')
    have = {s.get_name() for s in top.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()} | set(dir(builtins)) \
        | {'__file__', '__name__', '__doc__'}
    lost = set()

    def walk(table):
        for sym in table.get_symbols():
            if sym.is_global() and sym.is_referenced() and sym.get_name() not in have and not sym.is_declared_global():
                lost.add((sym.get_name(), table.get_name()))
        for child in table.get_children():
            walk(child)

    walk(top)
    print(path, sorted(lost) or 'no undefined name')
