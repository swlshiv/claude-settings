#!/usr/bin/env python3
"""Turn one CI step's strace lines (stdin) into the repo files the step really used. One JSON file, written again every 15 s.
It keeps paths of this repo, git subcommands and program names only: no other path, no environment, no argument that may hold a token.

    strace -f --seccomp-bpf -qq -y -s 200 -e trace=%file,getdents64,sendfile,copy_file_range -e signal=none
           -o '|python3 -I filter2.py <root> <tracked list> <out.json> <script>' ...

A raw copy (sendfile, copy_file_range) is no use of a file: it counts only when the copy is opened later.
Kinds: E used in place, I used through a copy, T a same-named path of another tree, H read only by git in a copy, K copied and never used,
S found by a stat, M looked for and missing, L folder listed, Z folder listed only by a process that copied from it, D the copy's folder
listed, G a git command that read this checkout's .git, W a file git opened in this checkout."""
import collections
import json
import os
import re
import signal
import sys
import time

root = sys.argv[1].rstrip("/").encode()
tracked_file, out, script = sys.argv[2:5]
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
prefix = root + b"/"
QUOTED = re.compile(rb'"((?:[^"\\]|\\.)*)"')
SECRET = re.compile(rb"extraheader|authorization|token|password|bearer|x-access", re.I)
RESULT = re.compile(rb"\)\s+= (-?\d+)(?:<([^>]*)>)?")
FDPATH = re.compile(rb"\d+<([^>]*)>")
PYC = re.compile(rb"^(.*/)?__pycache__/([^/]+?)\.?cpython-\d+(?:\.opt-\d)?\.pyc(?:\.\d+)?$")
OPENS = (b"openat", b"open", b"openat2")
opened = collections.Counter()   # absolute path -> read opens, git's left out
copied = collections.Counter()   # absolute path -> raw copies made from it
origin = {}                      # absolute path of a copy -> the checkout path it holds
by_git = set()                   # absolute paths git opened to read
stat, missing = set(), set()     # absolute paths
listed = collections.defaultdict(set)   # folder -> pids that listed it
copier = collections.defaultdict(set)   # folder -> pids that copied a file out of it
used_by = collections.defaultdict(set)  # program label -> checkout paths it used in place
label, is_git, pending, git, lines = {}, set(), {}, {}, 0


def source(path):
    """The checkout-relative path of `path`, a compiled Python file read as its source; None outside the checkout or in .git."""
    if not path.startswith(prefix):
        return None
    rel = path[len(prefix):]
    if rel == b".git" or rel.startswith(b".git/"):
        return None
    m = PYC.match(rel)
    return (m.group(1) or b"") + m.group(2) + b".py" if m else rel


def tail_in(path, names):
    parts = path.strip(b"/").split(b"/")
    for i in range(len(parts) - 1):
        t = b"/".join(parts[i:])
        if t in names:
            return t
    return None


def result():
    found = collections.defaultdict(set)
    for path, n in opened.items():
        used = n > copied.get(path, 0)
        rel = source(path)
        if rel is not None:
            found["E" if used else "K"].add(rel)
            continue
        src = origin.get(path)
        if src is not None:
            found["I" if used else "K"].add(src)
            continue
        m = PYC.match(path)
        plain = (m.group(1) or b"") + m.group(2) + b".py" if m else path
        if plain in origin:
            found["I"].add(origin[plain])
        elif used and plain.rsplit(b"/", 1)[-1] in base:
            t = tail_in(plain, tracked)
            if t:
                found["T"].add(t)
    for path in by_git:
        rel = source(path)
        if rel is not None:
            found["W"].add(rel)
        else:
            t = origin.get(path) or (tail_in(path, tracked) if path.rsplit(b"/", 1)[-1] in base else None)
            if t:
                found["H"].add(t)
    for kind, paths in (("S", stat), ("M", missing)):
        for path in paths:
            rel = source(path)
            if rel is not None and b"__pycache__" not in rel:
                found[kind].add(rel)
    for folder, pids in listed.items():
        only_copy = pids <= copier.get(folder, set())
        if folder == root or folder.startswith(prefix):
            rel = b"." if folder == root else folder[len(prefix):]
            if not rel.startswith(b".git") and b"__pycache__" not in rel:
                found["Z" if only_copy else "L"].add(rel)
        elif not only_copy and folder.rsplit(b"/", 1)[-1] in folder_base:
            t = tail_in(folder, folders)
            if t:
                found["D"].add(t)
    found["K"] -= found["E"] | found["I"]
    found["H"] -= found["E"] | found["I"] | found["T"]
    return found


def dump():
    text = open(script, encoding="utf-8", errors="replace").read() if os.path.exists(script) else ""
    u = lambda p: p.decode("utf-8", "replace")
    got = {k: sorted(map(u, v)) for k, v in result().items() if v}
    got["G"] = sorted({u(g) for g in git.values()})
    tops = sorted(((len(v), u(k)) for k, v in used_by.items()), reverse=True)[:25]
    with open(out + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"script": text, "lines": lines, "kinds": got, "programs": tops}, f)
    os.replace(out + ".tmp", out)


def stop(*_):
    dump()
    os._exit(0)


def read_open(pid, path):
    if pid in is_git:
        by_git.add(path)
        return
    opened[path] += 1
    rel = source(path)
    if rel is not None:
        used_by[label.get(pid, b"?")].add(rel)


signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGINT, stop)
last = time.time()
for line in sys.stdin.buffer:
    lines += 1
    if not lines & 0xFFFF and time.time() - last > 15:
        dump()
        last = time.time()
    pid = line[:line.find(b" ")]
    i = line.find(b"(")
    r = line.find(b" resumed>")
    if 0 <= r and 0 <= line.find(b"<... ") < r:
        flags = pending.pop(pid, None)
        if flags is not None:
            m = RESULT.search(line, r)
            if m and not m.group(1).startswith(b"-") and m.group(2) and not flags:
                read_open(pid, m.group(2))
        continue
    if i < 0:
        continue
    head = line[:i].split()
    if not head:
        continue
    call = head[-1]
    if call == b"getdents64":
        m = FDPATH.search(line, i)
        if m:
            listed[m.group(1)].add(pid)
        continue
    if call in (b"sendfile", b"copy_file_range"):
        paths = FDPATH.findall(line, i)
        if len(paths) >= 2:
            dst, src = paths[:2] if call == b"sendfile" else paths[1::-1]
            if dst not in origin or origin[dst] is None:
                copied[src] += 1
                rel = source(src)
                origin[dst] = rel if rel is not None else origin.get(src)
                if origin[dst] is None:
                    del origin[dst]
                copier[src.rsplit(b"/", 1)[0]].add(pid)
        continue
    q = line.find(b'"', i)
    if q < 0:
        continue
    e = line.find(b'"', q + 1)
    path = line[q + 1:e]
    if call == b"execve":
        args = [m.group(1) for m in QUOTED.finditer(line, e + 1)]
        name = args[0].rsplit(b"/", 1)[-1] if args else b"?"
        if name == b"git" or path.endswith(b"/git"):
            is_git.add(pid)
            git[pid] = None
            git[pid] = b" ".join(a[:80] for a in args[1:14] if not SECRET.search(a))
        else:
            is_git.discard(pid)
        rest = next((a.rsplit(b"/", 1)[-1] for a in args[1:4] if not a.startswith(b"-") and b"/" in a or a.endswith((b".py", b".sh", b".mjs"))), b"")
        label[pid] = (name + b" " + rest).strip()[:80]
    if not path.startswith(b"/"):
        a = line.find(b"<", i, q)
        if a < 0:
            continue
        path = line[a + 1:line.find(b">", a)] + b"/" + path
    path = os.path.normpath(path)
    if pid in is_git and path.startswith(prefix + b".git"):
        git[(pid, "read")] = git.get(pid) or b"?"
    if call in OPENS:
        write = b"O_WRONLY" in line[e:] or b"O_RDWR" in line[e:] or b"O_CREAT" in line[e:]
        if b"<unfinished" in line[e:]:
            pending[pid] = write
            continue
        m = RESULT.search(line, e)
        if not m or m.group(1).startswith(b"-"):
            missing.add(path)
        elif write:
            opened.pop(path, None)
            if not path.startswith(prefix) and path.rsplit(b"/", 1)[-1] in base and path not in origin:
                t = tail_in(path, tracked)
                if t and pid in is_git or t and label.get(pid, b"").startswith((b"tar", b"bsdtar")):
                    origin[path] = t
        elif b"O_DIRECTORY" not in line[e:]:
            read_open(pid, m.group(2) or path)
    elif call == b"execve":
        if RESULT.search(line, e) and b" = 0" in line[e:]:
            read_open(pid, path)
    elif b" = -1 " in line[e:]:
        missing.add(path)
    else:
        stat.add(path)
git = {k: v for k, v in git.items() if isinstance(k, tuple) and v}
dump()
