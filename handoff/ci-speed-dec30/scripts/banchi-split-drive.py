"""drive.py <checkout> <group module> <comma list of files to normalise or -> [check names...]"""
import ast, importlib, os, sys, time, traceback
root, group, files, names = sys.argv[1], sys.argv[2], sys.argv[3], set(sys.argv[4:])
os.chdir(root); sys.path.insert(0, root)
os.environ['PATH'] = os.path.dirname(sys.executable) + os.pathsep + os.environ['PATH']
os.environ['BANCHI_HARNESS'] = '1'; os.environ['PYTHONDONTWRITEBYTECODE'] = '1'; sys.dont_write_bytecode = True
for f in ([] if files == '-' else files.split(',')):
    t = open(f, encoding='utf-8').read()
    open(f, 'w', encoding='utf-8').write(ast.unparse(ast.parse(t)))
from harness.tests.home import isolated_home
from harness.tests import Checks
with isolated_home():
    t7 = importlib.import_module('harness.tests.t7_store_and_seams')
    from harness import t7_run_support
    mod = importlib.import_module('harness.tests.t7.' + group)
    with t7_run_support.refused_network():
        for c in mod.CHECKS:
            if names and c.__name__ not in names: continue
            s = Checks(); t = time.time(); t7_run_support.name_check(c.__name__)
            try:
                with t7.hermetic(): c(s)
                bad = [l for l in s.lines if l.startswith('  FAIL')]
                kind = 'RED' if bad else 'ok'
                extra = ' || '.join(bad)[:700]
            except BaseException as e:
                kind = 'CRASH'; tb = traceback.extract_tb(e.__traceback__)
                extra = '%s: %s @ %s' % (type(e).__name__, str(e)[:300], ' < '.join('%s:%d' % (os.path.basename(x.filename), x.lineno) for x in tb[-3:]))
            print('ROW %s %s %.1f %s' % (kind, c.__name__, time.time() - t, extra), flush=True)
print('END')
