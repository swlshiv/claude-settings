"""Run named cases of hooks/test_ci_wake.py with the fake verdict's appends as Windows makes them: seek to the end, then
write there. usage: append-proof.py <test_ci_wake.py> <case> [<case> ...]"""
import sys

path, cases = sys.argv[1], sys.argv[2:]
text = open(path, encoding="utf-8").read()
WIN = '''
import builtins
class _WinAppend:
    def __init__(self, path): self.path = path
    def __enter__(self):
        self.fd = os.open(self.path, os.O_WRONLY | os.O_CREAT, 0o644)
        self.at = os.lseek(self.fd, 0, os.SEEK_END)
        return self
    def write(self, s):
        _real_sleep(0.2)
        os.pwrite(self.fd, s.encode("utf-8"), self.at)
    def __exit__(self, *a): os.close(self.fd)
def open(path, mode="r", **kw):
    return _WinAppend(path) if mode == "a" else builtins.open(path, mode, **kw)
'''
old = "HOSTS = []   # the Host of each call"
assert text.count(old) == 1
text = text.replace(old, WIN.strip("\n") + "\n" + old)
text = text[:text.rindex('if __name__ == "__main__":')]
sys.argv = [path]
g = {"__file__": path, "__name__": "proof"}
exec(compile(text, path, "exec"), g)
sys.exit(g["main"](cases))
