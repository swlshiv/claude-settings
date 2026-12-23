#!/usr/bin/env python3
"""Measure whether a planted pair can be told from a real test by the frame of its block in a spot-check pack.

    python3 lint/spot_check_frame_measure.py PACKS_DIR KEY_DIR

The frame of a block is everything about it except what its code says: its group, the new / edited / old mix of its group,
the neighbours listed under it and their markers, how many of them its adjacent blocks list too, its place in the pack, and
the length of its code. A raw item (the added lines of a test file with no case splitter) has its own frame: the language its
header names, whether its code reads as Python, the two together (Python code under a ".mjs" header), its length and its
place. If any frame field picks planted pairs out of the pack, the agent's hit rate on plants says nothing about its hit rate
on real repeats.

This reads the packs as an agent sees them (never the pack script's inputs) and the key folder to know which target block
is a plant's first side. It prints, for each frame field, how the plants and the real targets spread over the field's
values. It then tries every single-field rule (field equals a value, field at most or at least a cut) as a way to pick
plants, and prints the best by exact hypergeometric tail, corrected for the number of rules tried. A rule picks plants
"better than their share" only when its corrected p-value is under 0.05.

It reads files once and starts nothing else. Exit 0 when no rule beats the plants' share, 1 when some rule does, 2 on
`unknown: <why>` (a folder it cannot read).
"""
import argparse
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import spot_check_pack  # noqa: E402  (the one home of the token estimate and of Unknown)

HEADER = re.compile(r"^### (T\d+) \[(\w+)\](?: group (G\d+))?( \(shown above\))?")
RAW_HEADER = re.compile(r"^### (T\d+) \[raw\] added lines, (.*); no old twins$")
PY_LINE = re.compile(r"\s*(async )?def \w+\(.*\):\s*$|(from \S+ )?import [\w., ]+$|\s*sh\(")  # a line only Python code has
EXT = re.compile(r"for (\.\w+) files")
NEAR = re.compile(r"^Nearest to (T\d+), most alike first:$")
ALPHA = 0.05
BANDS = 5  # the length field is cut into this many bands, each holding an equal share of the real targets


def parse_pack(text):
    """[{id, status, group, shown, chars, near: [{id, status, group, shown}], pos}] for each target block, in order, and
    the number of blocks (targets and raw items). A block ends where the next target's own header begins."""
    events, chars, in_code, cur = [], {}, False, None
    for line in text.split("\n"):
        if line.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            if cur:
                chars[cur] = chars.get(cur, 0) + len(line) + 1
            continue
        m = HEADER.match(line)
        if m:
            cur = m.group(1) if not m.group(4) else None
            events.append(("hdr", m.group(1), m.group(2), m.group(3), bool(m.group(4))))
            continue
        m = NEAR.match(line)
        if m:
            events.append(("near", m.group(1)))
    head_at = {}  # the position of each near line's own target header: the last header of that id before the line
    for at, ev in enumerate(events):
        if ev[0] == "near":
            head_at[at] = max(k for k in range(at) if events[k][0] == "hdr" and events[k][1] == ev[1])
    blocks, raws, nears = [], sum(1 for e in events if e[0] == "hdr" and e[2] == "raw"), sorted(head_at)
    for n, at in enumerate(nears):
        stop = head_at[nears[n + 1]] if n + 1 < len(nears) else len(events)
        near = []
        for e in events[at + 1:stop]:  # a raw item, which has no neighbour list, ends this one
            if e[0] == "hdr" and e[2] == "raw":
                break
            if e[0] == "hdr":
                near.append(dict(id=e[1], status=e[2], group=e[3], shown=e[4]))
        head = events[head_at[at]]
        blocks.append({"id": head[1], "status": head[2], "group": head[3], "shown": head[4], "near": near})
    seen = {}  # a real id wears one marker and one group wherever it shows
    for e in events:
        if e[0] == "hdr" and e[2] != "raw":
            seen.setdefault(e[1], set()).add((e[2], e[3]))
    for b in blocks:
        b["split"] = sum(1 for i in [b["id"]] + [n["id"] for n in b["near"]] if len(seen[i]) > 1)
        b["chars"] = chars.get(b["id"], 0)
    for k, b in enumerate(blocks):
        b["pos"] = k / float(max(1, len(blocks) - 1))
    return blocks, len(blocks) + raws


def parse_raw(text):
    """[{id, why, chars, py, pos}] for each raw item of a pack: the id, the header's reason, the characters of its code, whether
    one of its lines is one only Python code has, and its place among the raw items (0 to 1)."""
    items, in_code, cur = [], False, None
    for line in text.split("\n"):
        if line.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            if cur is not None:
                cur["chars"] += len(line) + 1
                cur["py"] = cur["py"] or bool(PY_LINE.match(line))
            continue
        m = RAW_HEADER.match(line)
        cur = dict(id=m.group(1), why=m.group(2), chars=0, py=False) if m else None
        if cur:
            items.append(cur)
    for k, it in enumerate(items):
        it["pos"] = k / float(max(1, len(items) - 1))
    return items


def load_raw(packs_dir, key):
    """The raw items of every pack as rows for measure(): a plant is either side of a planted pair framed on a raw item."""
    rows = []
    try:
        for pack_id in sorted(key["packs"]):
            with open(os.path.join(packs_dir, pack_id + ".md"), encoding="utf-8") as fh:
                items = parse_raw(fh.read())
            plant_ids = set(i for p in key["packs"][pack_id]["plants"] for i in p["ids"])
            for it in items:
                it["plant"], it["pack"] = it["id"] in plant_ids, pack_id
            rows.extend(items)
    except (OSError, ValueError, KeyError) as err:
        raise spot_check_pack.Unknown("the packs in %s cannot be read (%s)" % (packs_dir, err))
    return rows


def load(packs_dir, key_dir):
    try:
        with open(os.path.join(key_dir, "key.json"), encoding="utf-8") as fh:
            key = json.load(fh)
        rows = []
        for pack_id in sorted(key["packs"]):
            with open(os.path.join(packs_dir, pack_id + ".md"), encoding="utf-8") as fh:
                blocks, total = parse_pack(fh.read())
            plant_ids = set(p["ids"][0] for p in key["packs"][pack_id]["plants"])
            groups = {}
            for b in blocks:  # the make-up of a group: each id once, however often its header shows
                for member in [b] + b["near"]:
                    if member["group"]:
                        groups.setdefault(member["group"], {})[member["id"]] = member["status"]
            for k, b in enumerate(blocks):
                aside = set(n["id"] for o in blocks[max(0, k - 1):k] + blocks[k + 1:k + 2] for n in o["near"])
                b["shared"] = len(set(n["id"] for n in b["near"]) & aside)
                b["plant"] = b["id"] in plant_ids
                b["pack"] = pack_id
                b["groupmix"] = dict((s, sum(1 for v in groups[b["group"]].values() if v == s)) for s in ("new", "edited", "old"))
                b["prev_same"] = k > 0 and blocks[k - 1]["group"] == b["group"]
                b["next_same"] = k + 1 < len(blocks) and blocks[k + 1]["group"] == b["group"]
            rows.extend(blocks)
            key["packs"][pack_id]["groups"] = groups
        return key, rows
    except (OSError, ValueError, KeyError, StopIteration) as err:
        raise spot_check_pack.Unknown("the packs in %s or the key in %s cannot be read (%s)" % (packs_dir, key_dir, err))


def fields(b):
    """{field: value} of the frame of one target block. Numbers are compared by at-most and at-least cuts; the rest by equality."""
    if "why" in b:
        header_py = not EXT.search(b["why"]) or EXT.search(b["why"]).group(1) == ".py"
        code_py = b["py"]
        return {"header names": (EXT.search(b["why"]).group(1) if EXT.search(b["why"]) else "python"),
                "code reads as Python": code_py, "Python code under a non-Python header": code_py and not header_py,
                "place in the pack": b["pos"], "length": b["chars"] // spot_check_pack.CHARS_PER_TOKEN}
    near = b["near"]
    mix = b["groupmix"]
    f = {
        "group size": mix["new"] + mix["edited"] + mix["old"],
        "group new count": mix["new"],
        "group edited count": mix["edited"],
        "group old count": mix["old"],
        "group is one new and one old": mix["new"] == 1 and mix["old"] == 1 and mix["edited"] == 0,
        "group holds no other block than this one's neighbours": all(n["group"] != b["group"] for n in near),
        "ids with two different headers": b["split"],
        "neighbours listed": len(near),
        "target marker": b["status"],
        "target shown above": b["shown"],
        "neighbour markers": " ".join(sorted(n["status"] for n in near)),
        "neighbours marked new or edited": sum(1 for n in near if n["status"] != "old"),
        "neighbours shown above": sum(1 for n in near if n["shown"]),
        "first neighbour shown above": bool(near) and near[0]["shown"],
        "neighbours in the target's group": sum(1 for n in near if n["group"] == b["group"]),
        "first neighbour in the target's group": bool(near) and near[0]["group"] == b["group"],
        "first neighbour marker": near[0]["status"] if near else "none",
        "distinct neighbour groups": len(set(n["group"] for n in near)),
        "neighbours the blocks above and below list too": b["shared"],
        "same group as the block above": b["prev_same"],
        "same group as the block below": b["next_same"],
        "place in the pack": b["pos"],
        "length": b["chars"] // spot_check_pack.CHARS_PER_TOKEN,
    }
    return f


NUMERIC = ("ids with two different headers", "group size", "group new count", "group edited count", "group old count", "neighbours listed",
           "neighbours marked new or edited", "neighbours shown above", "neighbours in the target's group",
           "distinct neighbour groups", "neighbours the blocks above and below list too", "place in the pack", "length")


def hyper_tail(total, plants, drawn, hit, upper):
    """P(X >= hit) when upper, else P(X <= hit): X plants among `drawn` blocks picked from `total` that hold `plants`."""
    lo, hi = max(0, drawn - (total - plants)), min(drawn, plants)
    denom = math.comb(total, drawn)
    ks = range(hit, hi + 1) if upper else range(lo, hit + 1)
    return min(1.0, sum(math.comb(plants, k) * math.comb(total - plants, drawn - k) for k in ks) / denom)


def bands_of(values, n):
    """n-1 cut values that split the real targets' values into n bands of near-equal size."""
    ordered = sorted(values)
    return [ordered[(len(ordered) * i) // n] for i in range(1, n)]


def band_label(value, cuts):
    """A sortable name of the band that `value` falls in: below the first cut, between two, or at the last cut and above."""
    k = sum(1 for c in cuts if value >= c)
    low = "min" if k == 0 else cuts[k - 1]
    high = "max" if k == len(cuts) else cuts[k]
    return "%d: %s to below %s" % (k + 1, round(low, 2) if low != "min" else low, round(high, 2) if high != "max" else high)


def measure(rows, out=print, what="targets"):
    plants = [r for r in rows if r["plant"]]
    real = [r for r in rows if not r["plant"]]
    total, hits = len(rows), len(plants)
    if not plants or not real:
        raise spot_check_pack.Unknown("the packs hold %d plants and %d real targets" % (len(plants), len(real)))
    frames = [(r, fields(r)) for r in rows]
    out("blocks: %d %s, of which %d are planted (share %.1f%%)" % (total, what, hits, 100.0 * hits / total))
    tried = []
    for name in sorted(frames[0][1]):
        seen = sorted(set(f[name] for _, f in frames))
        cuts = sorted(set(bands_of([f[name] for r, f in frames if not r["plant"]], BANDS))) if name in NUMERIC and len(seen) > 8 else None
        values = {}
        for r, f in frames:
            v = f[name] if cuts is None else band_label(f[name], cuts)
            values.setdefault(v, [0, 0])[0 if r["plant"] else 1] += 1
        out("")
        out("%s%s" % (name, "" if cuts is None else " (bands, each about a fifth of the real targets)"))
        for v in sorted(values, key=lambda x: (isinstance(x, str), x)):
            p, q = values[v]
            out("  %-34s plants %3d (%5.1f%%)   real %5d (%5.1f%%)" % (v, p, 100.0 * p / hits, q, 100.0 * q / len(real)))
            tried.append((name, name + " = " + str(v), p, p + q))
        if name in NUMERIC:
            for v in seen if len(seen) <= 12 else bands_of([f[name] for r, f in frames if not r["plant"]], 10):
                for sign in ("<=", ">="):
                    drawn = [(r["plant"]) for r, f in frames if (f[name] <= v if sign == "<=" else f[name] >= v)]
                    tried.append((name, "%s %s %s" % (name, sign, round(v, 2) if isinstance(v, float) else v), sum(drawn), len(drawn)))
    rules = [t for t in tried if 0 < t[3] < total]
    scored = []
    for name, rule, hit, drawn in rules:
        p = min(hyper_tail(total, hits, drawn, hit, True), hyper_tail(total, hits, drawn, hit, False))
        scored.append((min(1.0, p * 2 * len(rules)), p, rule, hit, drawn, name))
    scored.sort()
    out("")
    out("single-field rules tried: %d (each read both ways: p is doubled, then times %d)" % (len(rules), len(rules)))
    out("the best rule of each field (picks / blocks it matches, precision, against the plants' share %.1f%%):" % (100.0 * hits / total))
    best = {}
    for row in scored:
        best.setdefault(row[5], row)
    for corrected, p, rule, hit, drawn, name in sorted(best.values()):
        out("  %-46s %3d of %4d  precision %5.1f%%  corrected p %.3g%s" % (
            rule, hit, drawn, 100.0 * hit / drawn, corrected, "   <-- picks plants out" if corrected < ALPHA else ""))
    beaten = sorted(set(row[5] for row in scored if row[0] < ALPHA))
    out("")
    out("%s" % ("fields whose rules pick plants out better than their share (corrected p under %.2f): %s" % (ALPHA, ", ".join(beaten))
                if beaten else "no single-field rule picks plants better than their share (best corrected p %.3g, limit %.2f)" % (
                    scored[0][0], ALPHA)))
    return 1 if beaten else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("packs", help="the folder of pack-NN.md files")
    ap.add_argument("key", help="the key folder that holds key.json (never give it to an agent)")
    args = ap.parse_args(argv)
    try:
        key, rows = load(args.packs, args.key)
        print("since %s, head %s, packs %d" % (key["since"][:10], key["head"][:10], len(key["packs"])))
        planted = sum(1 for k in key["packs"].values() for _ in k["plants"])
        groups = [g for k in key["packs"].values() for g in k["groups"].values()]
        print("planted pairs: %d; groups: %d, of them one new and one old block only: %d" % (
            planted, len(groups), sum(1 for g in groups if sorted(g.values()) == ["new", "old"])))
        print_plant_groups(key)
        raw = load_raw(args.packs, key)
        code = measure(rows)
        if any(r["plant"] for r in raw):
            print("")
            print("raw items (a planted pair in a pack of raw items only is two of them):")
            code = max(code, measure(raw, what="raw items"))
        else:
            print("")
            print("no planted pair stands on a raw item in these packs, so the raw-item fields are not measured")
        return code
    except spot_check_pack.Unknown as err:
        print("unknown: %s" % err)
        return 2


def print_plant_groups(key):
    """The two counts the plan's fix check read: plant groups holding no real block, and the one-new-one-old groups that are plants."""
    alone, pair_groups, plant_pairs = 0, 0, 0
    for pack in key["packs"].values():
        plant_ids = set(i for p in pack["plants"] for i in p["ids"])
        for g in pack["groups"].values():
            has_plant = any(i in plant_ids for i in g)
            real_in = [i for i in g if i not in plant_ids]
            if has_plant and not real_in:
                alone += 1
            if sorted(g.values()) == ["new", "old"]:
                pair_groups += 1
                plant_pairs += 1 if has_plant else 0
    print("groups holding a plant and no real block: %d; groups of one new and one old block that hold a plant: %d of %d" % (
        alone, plant_pairs, pair_groups))


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks"))
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
