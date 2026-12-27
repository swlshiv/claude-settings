"""Give the fake verdict of hooks/test_ci_wake.py one locked append for its three logs."""
import sys

p = sys.argv[1]
s = open(p, encoding="utf-8").read()


def sub(old, new):
    global s
    assert s.count(old) == 1, (s.count(old), old)
    s = s.replace(old, new)


sub('''VERDICT_SRC = r\'\'\'
import json, os, runpy, sys, time
''', '''VERDICT_SRC = r\'\'\'
import json, os, runpy, sys, threading, time
''')
sub('''HOSTS = []   # the Host of each call, kept alive so that no later Host reuses its id

def _sleep(seconds):
''', '''HOSTS = []   # the Host of each call, kept alive so that no later Host reuses its id
_LOG_LOCK = threading.Lock()

def _append(path, line):
    # The hook runs its watches as threads of one process. On Windows an append seeks to the end and then writes, so
    # two at once write to one place and one line is lost: one thread at a time.
    with _LOG_LOCK, open(path, "a", encoding="utf-8") as f:
        f.write(line + "\\n")

def _sleep(seconds):
''')
sub('''        with open(os.environ["MAIN_VERDICT_SLEEPS"], "a", encoding="utf-8") as f:
            f.write(json.dumps({"caller": sys._getframe(1).f_code.co_name, "seconds": seconds}) + "\\n")
''', '''        _append(os.environ["MAIN_VERDICT_SLEEPS"],
                json.dumps({"caller": sys._getframe(1).f_code.co_name, "seconds": seconds}))
''')
sub('''    with open(log, "a", encoding="utf-8") as f:
        f.write(json.dumps({"args": strings, "run_done": done, "answer": outcome, "host": id(host),
                            "ignore": sorted(getattr(host, "ignore", None) or {})}) + "\\n")
''', '''    _append(log, json.dumps({"args": strings, "run_done": done, "answer": outcome, "host": id(host),
                             "ignore": sorted(getattr(host, "ignore", None) or {})}))
''')
sub('''        with open(os.environ["MAIN_VERDICT_CONFIG_LOG"], "a", encoding="utf-8") as f:
            f.write("read\\n")
''', '''        _append(os.environ["MAIN_VERDICT_CONFIG_LOG"], "read")
''')
open(p, "w", encoding="utf-8", newline="\n").write(s)
