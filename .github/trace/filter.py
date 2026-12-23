#!/usr/bin/env python3
"""Turn one CI step's strace lines (stdin) into the repo paths the step touched. Writes one JSON file, again every 15 s, so a stopped step keeps
its data. It keeps paths of this repo and git subcommands only: no other path, no environment, no argument that may hold a token.

    strace -f --seccomp-bpf -y -e trace=%file,getdents64 -o '|python3 -I filter.py <root> <tracked list> <out.json> <script>' ...

Kinds: O opened, S other named access that found it, M named and not there, L folder listed, C same relative path opened in another tree,
D the same folder listed in another tree, G a git command that read this checkout's .git, R a relative name with an unknown folder."""
import json
import os
import re
import signal
import sys
import time

root, tracked_file, out, script = [a.encode() if i < 1 else a for i, a in enumerate(sys.argv[1:5])]
root = root.rstrip(b"/")
with open(tracked_file, "rb") as f:
    tracked = {p for p in f.read().split(b"\0") if p}
base = {p.rsplit(b"/", 1)[-1] for p in tracked}
folders = set()
for p in tracked:
    d = p
    while b"/" in d:
        d = d.rsplit(b"/", 1)[0]
        folders.add(d)
folder_base = {d.rsplit(b"/", 1)[-1] for d in folders}
QUOTED = re.compile(rb'"((?:[^"\\]|\\.)*)"')
SECRET = re.compile(rb"extraheader|authorization|token|password|bearer|x-access", re.I)
seen, found, git, lines = set(), set(), {}, 0
prefix = root + b"/"


def tail_in(path, names):
    """The longest tail of `path` with a folder in it that is one of `names`."""
    parts = path.strip(b"/").split(b"/")
    for i in range(len(parts) - 1):
        tail = b"/".join(parts[i:])
        if tail in names:
            return tail
    return None


def dump():
    text = open(script, encoding="utf-8", errors="replace").read() if os.path.exists(script) else ""
    tmp = out + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"script": text, "lines": lines, "found": sorted(k + " " + p.decode("utf-8", "replace") for k, p in found)}, f)
    os.replace(tmp, out)


def add(kind, path):
    path = os.path.normpath(path)
    if path == root:
        found.add((kind, b"."))
    elif path.startswith(prefix):
        rel = path[len(prefix):]
        if not rel.startswith(b".git/") and rel != b".git":
            found.add((kind, rel))
    elif kind == "L":
        if path.rsplit(b"/", 1)[-1] in folder_base:
            t = tail_in(path, folders)
            if t:
                found.add(("D", t))
    elif kind == "O" and path.rsplit(b"/", 1)[-1] in base:
        t = tail_in(path, tracked)
        if t:
            found.add(("C", t))


def stop(*_):
    dump()
    os._exit(0)


signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGINT, stop)
last = time.time()
for line in sys.stdin.buffer:
    lines += 1
    if not lines & 0xFFFF and time.time() - last > 15:
        dump()
        last = time.time()
    i = line.find(b"(")
    if i < 0 or b"resumed>" in line[:i + 1]:
        continue
    head = line[:i].split()
    if not head:
        continue
    call, pid = head[-1], head[0]
    if call == b"getdents64":
        a = line.find(b"<", i)
        e = line.find(b">", a)
        key = (b"L", line[a + 1:e])
        if a > 0 and key not in seen:
            seen.add(key)
            add("L", key[1])
        continue
    q = line.find(b'"', i)
    if q < 0:
        continue
    e = line.find(b'"', q + 1)
    path = line[q + 1:e]
    if call == b"execve":
        args = [m.group(1) for m in QUOTED.finditer(line, e + 1)]
        if args and args[0].rsplit(b"/", 1)[-1] == b"git":
            git[pid] = b" ".join(a[:80] for a in args[1:14] if not SECRET.search(a))
        else:
            git.pop(pid, None)
    if not path.startswith(b"/"):
        a = line.find(b"<", i, q)
        if a < 0:
            key = (b"R", path)
            if key not in seen:
                seen.add(key)
                if path in tracked:
                    found.add(("R", path))
            continue
        path = line[a + 1:line.find(b">", a)] + b"/" + path
    missing = b" = -1 " in line[e:]
    kind = "M" if missing else "O" if call in (b"openat", b"open", b"openat2", b"execve") else "S"
    key = (kind, path)
    if pid in git and path.startswith(prefix + b".git"):
        found.add(("G", git[pid]))
    if key in seen:
        continue
    seen.add(key)
    add(kind, path)
dump()
