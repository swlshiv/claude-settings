#!/usr/bin/env python3
"""The session-start lines of a child repo, run by hooks/session_start.sh.

    python3 hooks/child_start.py <pointer checkout> [<checkout>]

It prints in a repo of the owner other than claude-settings, and, with no <checkout>, in a folder that is no checkout:
1. The names of the standing grants of claude-settings, some of which hold in other repos. They sit in the pointer
   checkout's .claude/CLAUDE.md, which loads in claude-settings only. The names are read from the bold names under `## Standing grants` at each start, so
   no list is copied. A grants file that cannot be read is said. No pointer checkout prints nothing.
2. With a <checkout>, what its setup lacks: one line from the `lag` group of lint/compliance_probes.py (roadmap step
   c-lag). Nothing when it is in shape; one `unknown` line when it cannot be read.

An installed copy (no docs/children.txt beside its hooks/ folder) reads the lint and the child list of the pointer
checkout, and names its details command there.

Cost: one python start per session start. In a child repo it also imports the probes and runs one `git ls-files`. No
network, no file written.
"""
import contextlib
import io
import os
import re
import shlex
import sys

OWN = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


def code_root(pointer):
    """The folder whose hooks/ and lint/ run: this checkout, or `pointer` when this is a copy with no child list."""
    if (not os.path.isfile(os.path.join(OWN, "docs", "children.txt"))
            and pointer and os.path.isfile(os.path.join(pointer, "lint", "compliance_probes.py"))):
        return pointer
    return OWN


ROOT = code_root(sys.argv[1] if len(sys.argv) > 1 else "")
LINT = os.path.join(ROOT, "lint")
sys.path.insert(0, os.path.join(ROOT, "hooks"))
sys.path.insert(0, LINT)
import children  # noqa: E402  the one home of which repos are the owner's
import cut_list  # noqa: E402  the one home of a cut list's total line
import layout  # noqa: E402  the one home of a checkout's origin name
import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch

GRANTS_MAX = 399  # time-pinned-ok: characters of the grants line a person reads, names only
LAG_PREFIX = "lag: out - "


def grants_line(pointer):
    if not pointer or not os.path.isdir(pointer):
        return None
    path = os.path.join(pointer, ".claude", "CLAUDE.md").replace("\\", "/")
    names, inside = [], False
    try:
        with open(path, encoding="utf-8-sig") as handle:
            for line in handle:
                if line.startswith("## "):
                    inside = line.strip() == "## Standing grants"
                elif inside:
                    found = re.match(r"- \*\*(.+?)\*\*", line)
                    if found:
                        names.append(found.group(1).rstrip("."))
    except (OSError, UnicodeDecodeError):
        names = []
    if not names:
        return "standing grants: unknown, no grant name could be read from %s" % path
    for limit in range(len(names), -1, -1):
        parts = cut_list.render(names, limit)
        if parts[-1] == cut_list.total_line(len(names), len(names)):
            parts.pop()  # every name shows, so a total would read as one more name
        else:
            parts[-1] += " in total"
        line = "grants in claude-settings, each says which repos it covers (read it in %s before you act on it): %s" % (
            path, "; ".join(parts))
        if len(line) <= GRANTS_MAX:
            break
    return line


def lag_line(root):
    out = io.StringIO()
    try:
        import compliance_probes
        with contextlib.redirect_stdout(out):
            compliance_probes.GROUPS["lag"](root)
    except Exception as err:  # CannotRun too: each is a read that did not run
        return "child repo: unknown, the setup check could not run: %s" % " ".join(str(err).split())
    lines = out.getvalue().splitlines()
    if not lines or not lines[0].startswith(LAG_PREFIX):
        return None
    rows = [line.strip() for line in lines[1:]]
    names = [row.split(": ")[0] for row in rows if not row.startswith(("pinned on purpose", "unknown:"))]
    names += ["%s (unknown)" % row.split(": ")[1] for row in rows if row.startswith("unknown:")]
    return "child repo: %s setup item(s) missing: %s; details: python3 %s lag %s" % (
        lines[0][len(LAG_PREFIX):].split()[0], ", ".join(dict.fromkeys(names)),
        shlex.quote(os.path.join(LINT, "compliance_probes.py").replace("\\", "/")),
        shlex.quote(root.replace("\\", "/")))  # the checkout's top folder: the probe reads no subfolder


def main(argv):
    utf8_streams.force_utf8_streams()
    pointer, root = (argv + ["", ""])[:2]
    if root:
        slug = layout.repo_name(root)
        if slug is None or not children.is_owners(slug) or slug in {name.casefold() for name in children.SELVES}:
            return 0
    line = grants_line(pointer)
    if line:
        print(line, flush=True)  # printed before the slower check, so a stopped run keeps it
    line = lag_line(root) if root else None
    if line:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
