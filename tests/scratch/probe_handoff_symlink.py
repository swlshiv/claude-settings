#!/usr/bin/env python3
"""Scratch probe, not a pin: what the guard and the compaction hooks do when two session ids share one handoff file.

A.md is the real handoff. B.md is a symlink to it. Each session has its own flags under state/handoff/.
Every row builds a fresh temp config dir (the Case harness of hooks/test_handoff_wave2.py), drives the real
hook seams, and prints OBSERVED and EXPECTED. The expected value is the per-session isolation the design
intends, or the rule the design names for that state.

  PASS     observed equals expected
  FAIL     observed differs from expected, and the setup held
  UNKNOWN  the row could not be judged: a setup step failed, the guard crashed, a rule the row does not
           test refused the call, or the row is out of reach (the Write tool itself is not run)

Run one row:   python3 tests/scratch/probe_handoff_symlink.py --row N
Run all rows:  python3 tests/scratch/probe_handoff_symlink.py [--out FILE]
Exit: 0 all PASS, 1 any FAIL, 2 any UNKNOWN and no FAIL.
"""
import argparse
import contextlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
HOOKS = os.path.join(ROOT, "hooks")
sys.path.insert(0, HOOKS)
import test_handoff_wave2 as w  # noqa: E402  the one Case harness: temp config dir, seams, put()
import reread_check  # noqa: E402  in-process: audit_pending and audit_clear, the functions the guard calls

SECTIONS = ["Goal", "Working premises", "Where things stand", "Work in flight", "Next steps", "Files and commands"]
FULL = "# Handoff\n\n" + "".join("## %s\n\nline\n\n" % s for s in SECTIONS)
MISSING_GOAL = FULL.replace("## Goal\n\nline\n\n", "", 1)
GUARD_FILES = ["guard_handoff.py", "guard_write.py", "reread_check.py", "precompact_handoff.py"]


class Unknown(Exception):
    pass


def flag(c, sid, kind):
    return os.path.isfile(c.state("%s.%s" % (sid, kind)))


def flags(c, sid_kinds):
    return " ".join("%s.%s=%s" % (sid, kind, flag(c, sid, kind)) for sid, kind in sid_kinds)


@contextlib.contextmanager
def in_cfg(c):
    """CLAUDE_CONFIG_DIR, HOME and USERPROFILE name the case's temp home for an in-process call, then come back."""
    names = ("CLAUDE_CONFIG_DIR", "HOME", "USERPROFILE")
    saved = {k: os.environ.get(k) for k in names}
    os.environ.update(CLAUDE_CONFIG_DIR=c.cfg, HOME=c.home, USERPROFILE=c.home)
    try:
        yield
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def setup():
    """A.md is the real file, B.md a symlink to it, and both sessions have run the post-compact seam."""
    c = w.Case("symlink")
    os.makedirs(os.path.dirname(c.handoff("A")), exist_ok=True)
    w.put(c.handoff("A"), FULL)
    os.symlink(c.handoff("A"), c.handoff("B"))
    for sid in ("A", "B"):
        r = c.post_compact(sid)
        if r.returncode:
            raise Unknown("post-compact %s exit %d: %s" % (sid, r.returncode, r.stderr[-160:]))
    if not (flag(c, "A", "reread") and flag(c, "B", "reread") and flag(c, "A", "audit") and flag(c, "B", "audit")):
        raise Unknown("post-compact did not set both sessions' reread and audit flags")
    return c


def apply_state(c, sid, state):
    """0: as post-compact set it. 1: the session has read its own handoff. 2: also its audit is cleared (audit_clear,
    the step that ends a sent audit). Each step is checked, so a row never runs on a state it did not reach."""
    if state >= 1:
        r = c.read(sid, c.handoff(sid))
        if r.returncode:
            raise Unknown("read by %s exit %d" % (sid, r.returncode))
        if flag(c, sid, "reread"):
            raise Unknown("read by %s did not clear %s.reread" % (sid, sid))
    if state >= 2:
        with in_cfg(c):
            reread_check.audit_clear({"session_id": sid})
        if flag(c, sid, "audit"):
            raise Unknown("audit_clear did not clear %s.audit" % sid)


def guard_write(c, sid, path, content):
    """The guard's verdict on one Write from `sid`: "allowed" or "refused <rule>". A crash is UNKNOWN, since the
    guard fails open on one."""
    log = os.path.join(c.cfg, "guard.log")
    before = os.path.getsize(log) if os.path.isfile(log) else 0
    payload = {"session_id": sid, "hook_event_name": "PreToolUse", "tool_name": "Write",
               "tool_input": {"file_path": path, "content": content}, "cwd": c.proj}
    r = c.run(w.GUARD, "", payload)
    if r.returncode:
        raise Unknown("guard exit %d: %s" % (r.returncode, r.stderr[-160:]))
    new = b""
    if os.path.isfile(log):
        with open(log, "rb") as f:
            f.seek(before)
            new = f.read()
    if b"guard-crash" in new:
        raise Unknown("guard crashed on this call (guard-crash in guard.log)")
    out = r.stdout.strip()
    if not out:
        return "allowed"
    try:
        hso = json.loads(out).get("hookSpecificOutput") or {}
    except ValueError:
        raise Unknown("guard stdout is not JSON: %s" % out[:120])
    if hso.get("permissionDecision") == "deny":
        return "refused " + hso.get("permissionDecisionReason", "").split(":", 1)[0]
    return "allowed"


def judged(got, want):
    """A refusal by a rule this row does not test means the setup is not isolated: UNKNOWN, with the rule named."""
    if got != want and got.startswith("refused"):
        rule = got.split(" ", 1)[1]
        if want.startswith("refused") and rule == want.split(" ", 1)[1]:
            return
        raise Unknown("refused by %s, a rule this row does not test" % rule)


def write_row(sid, target, state, content, want):
    c = setup()
    apply_state(c, sid, state)
    got = guard_write(c, sid, c.handoff(target), content)
    judged(got, want)
    return got, want, ""


def read_row(reader, file_sid):
    c = setup()
    r = c.read(reader, c.handoff(file_sid))
    if r.returncode:
        raise Unknown("read exit %d" % r.returncode)
    want = "A.reread=%s B.reread=%s" % (reader != "A", reader != "B")
    return flags(c, [("A", "reread"), ("B", "reread")]), want, ""


def row_audit_pending():
    c = setup()
    apply_state(c, "A", 1)
    apply_state(c, "B", 1)
    with in_cfg(c):
        a = reread_check.audit_pending({"session_id": "A"})
        b = reread_check.audit_pending({"session_id": "B"})
    got = "A=%s B=%s" % (os.path.basename(a) or "none", os.path.basename(b) or "none")
    return got, "A=A.md B=B.md", ""


def row_audit_clear_isolated():
    c = setup()
    apply_state(c, "A", 1)
    apply_state(c, "B", 1)
    with in_cfg(c):
        reread_check.audit_clear({"session_id": "B"})
    return flags(c, [("A", "audit"), ("B", "audit")]), "A.audit=True B.audit=False", ""


def row_guard_audit_per_id():
    c = setup()
    apply_state(c, "A", 1)
    apply_state(c, "B", 2)
    got_a = guard_write(c, "A", c.handoff("A"), FULL)
    got_b = guard_write(c, "B", c.handoff("B"), FULL)
    judged(got_a, "refused compaction-audit")
    judged(got_b, "allowed")
    return "A=%s B=%s" % (got_a, got_b), "A=refused compaction-audit B=allowed", ""


def row_b_write_does_not_flag_a():
    c = setup()
    apply_state(c, "A", 2)
    apply_state(c, "B", 2)
    got = guard_write(c, "B", c.handoff("B"), FULL)
    judged(got, "allowed")
    return "A.reread=%s" % flag(c, "A", "reread"), "A.reread=False", "B.reread=%s after B's write" % flag(c, "B", "reread")


def row_static_links():
    hits = []
    for name in GUARD_FILES:
        with open(os.path.join(HOOKS, name), encoding="utf-8") as f:
            text = f.read()
        for token in ("islink", "lstat", "S_ISLNK"):
            if token in text:
                hits.append("%s:%s" % (name, token))
    return ",".join(hits) or "none", "none", ""


def row_write_tool_unknown():
    c = setup()
    os.makedirs(os.path.dirname(c.handoff("A")), exist_ok=True)
    with open(c.handoff("B"), "w", encoding="utf-8") as f:
        f.write(FULL + "changed\n")
    with open(c.handoff("A"), encoding="utf-8") as f:
        through = "changed" in f.read()
    raise Unknown("Claude Code's Write tool is outside the guard and was not run; plain open() on B.md reaches A.md: %s"
                  % through)


ROWS = {
    1: ("B reads B.md: B's flag clears, A's stays", lambda: read_row("B", "B")),
    2: ("B reads A.md, the real file: B's flag clears, A's stays", lambda: read_row("B", "A")),
    3: ("A reads B.md, the link: A's flag clears, B's stays", lambda: read_row("A", "B")),
    4: ("A reads A.md: A's flag clears, B's stays", lambda: read_row("A", "A")),
    5: ("A writes A.md, flagged after post-compact", lambda: write_row("A", "A", 0, FULL, "refused handoff-unread")),
    6: ("A writes A.md, after A's own read", lambda: write_row("A", "A", 1, FULL, "refused compaction-audit")),
    7: ("A writes A.md, after A's audit clear (B still flagged)", lambda: write_row("A", "A", 2, FULL, "allowed")),
    8: ("B writes B.md, flagged after post-compact", lambda: write_row("B", "B", 0, FULL, "refused handoff-unread")),
    9: ("B writes B.md, after B's own read", lambda: write_row("B", "B", 1, FULL, "refused compaction-audit")),
    10: ("B writes B.md through the link, after audit clear", lambda: write_row("B", "B", 2, FULL, "allowed")),
    11: ("B writes B.md through the link, Goal section missing", lambda: write_row("B", "B", 2, MISSING_GOAL,
                                                                              "refused handoff-sections")),
    12: ("A writes A.md, Goal section missing (control)", lambda: write_row("A", "A", 2, MISSING_GOAL,
                                                                       "refused handoff-sections")),
    13: ("static: no islink, lstat or S_ISLNK in the handoff guard and hook files", row_static_links),
    14: ("audit_pending names each session's own handoff path", row_audit_pending),
    15: ("audit_clear for B leaves A's audit flag", row_audit_clear_isolated),
    16: ("guard after B's audit clear: A refused, B allowed", row_guard_audit_per_id),
    17: ("B's allowed write does not set A's reread flag", row_b_write_does_not_flag_a),
    18: ("Claude Code's Write tool follows the link (outside the guard)", row_write_tool_unknown),
}


def run_row(n):
    title, fn = ROWS[n]
    try:
        got, want, info = fn()
    except Unknown as e:
        return "UNKNOWN", title, "-", "-", str(e)
    except Exception as e:  # a probe defect is UNKNOWN, never a FAIL on the guard
        return "UNKNOWN", title, "-", "-", "probe error: %s: %s" % (type(e).__name__, e)
    verdict = "PASS" if got == want else "FAIL"
    return verdict, title, got, want, info


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--row", type=int, choices=sorted(ROWS))
    ap.add_argument("--out", help="also write one line per row to this file")
    args = ap.parse_args(argv)
    numbers = [args.row] if args.row else sorted(ROWS)
    lines = []
    for n in numbers:
        verdict, title, got, want, info = run_row(n)
        line = "%2d %-7s %s | observed: %s | expected: %s%s" % (
            n, verdict, title, got, want, (" | " + info) if info else "")
        lines.append(line)
        print(line)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    verdicts = [ln.split()[1] for ln in lines]
    if "FAIL" in verdicts:
        return 1
    return 2 if "UNKNOWN" in verdicts else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
