import re, sys
def hunks(path):
    lines = open(path, encoding="utf-8", newline="").read().split("\n")
    out, parts, i = [], [], 0
    while i < len(lines):
        if lines[i].startswith("<<<<<<< "):
            ours, theirs = [], []
            i += 1
            while not lines[i].startswith("======="):
                ours.append(lines[i]); i += 1
            i += 1
            while not lines[i].startswith(">>>>>>> "):
                theirs.append(lines[i]); i += 1
            i += 1
            parts.append(("h", ours, theirs))
        else:
            parts.append(("t", lines[i])); i += 1
    return parts
def resolve(path, picks):
    """picks: per hunk, 'ours' | 'theirs' | 'both' | 'theirs+ours' | a function(ours, theirs) -> lines"""
    parts = hunks(path)
    n = sum(1 for p in parts if p[0] == "h")
    assert n == len(picks), (path, n, len(picks))
    out, k = [], 0
    for p in parts:
        if p[0] == "t":
            out.append(p[1]); continue
        ours, theirs, pick = p[1], p[2], picks[k]; k += 1
        if pick == "ours": out += ours
        elif pick == "theirs": out += theirs
        elif pick == "both": out += ours + [""] + theirs
        else: out += pick(ours, theirs)
    open(path, "w", encoding="utf-8", newline="").write("\n".join(out))
