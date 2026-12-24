"""The review log family of the merge tool (decision merge-split-by-family): the parser of the review log comment, its form's lines and patterns, the text a new one holds, and the next round a log owes.

merge/merge.py loads this file at its end, by path, as a new module for each copy of merge.py (`load_family`), so two copies of merge.py hold two copies of this code. It keeps each name here: `name = _rl.name`.
Each name that merge.py binds is read here as `_m.<name>` and never imported: two patterns read `_m` as this file loads, the rest when the code runs. `_m` is a view of that copy's own globals, set before this file runs. A patch of merge.<name> then reaches this code, and no copy reads another's names.
A name defined here is called here by its own name, so a test patches it as merge._rl.<name>; merge.py's own callers (main) and merge/merge_review_read.py (review_state) read the rebound merge.<name>.
This file never imports merge: under the guard the merge module is named merge_tool, so that import would load a second copy.
"""
_m = globals()["_m"]  # set by merge.py's load_family before this file runs; read as a global so that a static check sees it bound

REVIEW_CI_LINE = "CI: read live by merge --reviewed"  # the comment never stores CI state
REVIEW_KIND_READ = {"normal": "normal", "delete-only": "normal", "docs-only": "docs-only"}  # the Kind values a record may hold; a stale delete-only reads as normal
REVIEW_NETS = ("not owed", "zero", "positive", "negative")
REVIEW_MODEL = r"[A-Za-z0-9][A-Za-z0-9._-]*"
REVIEW_ROUND_LINE = rf"Round (\d+): ({'|'.join(_m.REVIEW_ROLES)}), ({REVIEW_MODEL}), ({'|'.join(_m.REVIEW_VERDICTS)})"  # the one form of a Round line, read by parse_review and unparsed_cause
REVIEW_GRANT = r"item \d+ [a-z], owner, \d{4}-\d{2}-\d{2} \d{2}:\d{2} (?:CST|CDT)"  # the cite of an old record's Grant line, read as history only
REVIEW_GRANT_RULING = r"own-(\d+)-[a-z]+"  # the other form of that cite: a ruling id of the pull request (grant_pr binds the number)
REVIEW_FIX_VERDICTS = _m.REVIEW_VERDICTS[:2]  # a fix verifier is PASS or FAIL, never PARTIAL (decision hold-unsafe-after-round-3)

def time_real(stamp):
    """True when `stamp`, which ends in `YYYY-MM-DD HH:MM CST|CDT`, holds a real date and time; the patterns alone let a month 99 or an hour 25 through."""
    try:
        _m.datetime.datetime.strptime(stamp[-len("YYYY-MM-DD HH:MM CST"):-4], "%Y-%m-%d %H:%M")
    except ValueError:
        return False
    return True

def grant_valid(cite):
    """True when `cite` is a whole cite whose date and time are a real time."""
    return bool(_m.re.fullmatch(REVIEW_GRANT, cite, _m.re.ASCII)) and time_real(cite)

def grant_pr(text):
    """-> (pr, cite) of a Grant text `#<pr>, <cite>` whose cite is one grant_valid accepts, or an own-<pr>-<letters> ruling id with the same pr, or
    None. Read only for old records: no new record holds a Grant line."""
    m = _m.re.fullmatch(r"#(\d+), (.*)", text, _m.re.ASCII)
    if not m:
        return None
    ruling = _m.re.fullmatch(REVIEW_GRANT_RULING, m.group(2), _m.re.ASCII)
    if ruling:
        return (int(m.group(1)), m.group(2)) if int(ruling.group(1)) == int(m.group(1)) else None
    return (int(m.group(1)), m.group(2)) if grant_valid(m.group(2)) else None

def review_body(n, head, rounds, net, fix=None, kind="normal"):
    """-> the record text, one field per line, in the order of the form. `rounds` is a list of (number, role, model, verdict). `kind` is printed as a
    `Kind: docs-only` line directly after Head, and only for docs-only. `fix` is None or the
    fix verifier (reviewed head, role, model, verdict), printed after the rounds and before Net value."""
    return "\n".join([_m.REVIEW_MARKER, f"PR: #{n}", f"Head: {head}",
                      *(["Kind: docs-only"] if kind == "docs-only" else []),
                      *(f"Round {i}: {role}, {model}, {verdict}" for i, role, model, verdict in rounds),
                      *([f"Fix check: {', '.join(fix)}"] if fix else []),
                      f"Net value: {net}", REVIEW_CI_LINE]) + "\n"

def header_end(lines):
    """-> (kind, index of the first line after the header) of the record `lines`. The header is the marker, PR and Head lines, then an optional
    `Kind:` line and an optional stale `Guard or check:` line, which an old record carries and which is read and ignored. kind is the line's value read
    through REVIEW_KIND_READ (a stale delete-only reads as normal), "normal" when there is no Kind line, and None for a value no record holds."""
    i, kind = 3, "normal"
    m = _m.re.fullmatch(r"Kind: (\S+)", lines[i], _m.re.ASCII) if len(lines) > i else None
    if m:
        kind, i = REVIEW_KIND_READ.get(m.group(1)), i + 1
        if len(lines) > i and _m.re.fullmatch(r"Guard or check: (\S+)", lines[i], _m.re.ASCII):
            i += 1
    return kind, i

def parse_review(text):
    """-> {n, head, kind, rounds, net, fix, grant}, or None when `text` is not a well-formed record: the marker is not the exact first line, a field is
    malformed or out of order, round numbers skip or open at neither 1 nor REVIEW_LAST_ROUND, or a round is above REVIEW_LAST_ROUND. One old form still parses, so that a reader of history reads it:
    a `Grant: #<pr>, <cite>` line directly after Head (and its Kind line), whose PR is the record's own, with a round REVIEW_LAST_ROUND + 1. No new record holds it: no round
    follows the last one (decision hold-unsafe-after-round-3). review_state never reads it done, and the review-log guard refuses a post of it. `grant` is None or that line's text. The rounds open at 1, or at REVIEW_LAST_ROUND. `fix` is None, or the one optional
    `Fix check: <40-hex reviewed head>, reviewer, <model>, PASS|FAIL` line (after the rounds, before Net value) as a (head, role, model, verdict)
    tuple; a malformed line, a second one, a round after it, or a reviewed head equal to Head is None. A line `Owner accepted: ...` (an old record's lift of a
    negative net value, which nothing lifts now) is no line of the form, so the record is None. Trailing blank lines are allowed. The
    record ends at the first line that is exactly `---`; it and everything after it (the GitHub attribution footer) are ignored."""
    lines = text.splitlines()
    if "---" in lines:
        lines = lines[:lines.index("---")]
    while lines and not lines[-1].strip():
        lines.pop()
    if len(lines) < 5 or lines[0] != _m.REVIEW_MARKER or lines[-1] != REVIEW_CI_LINE:
        return None
    pats = (r"PR: #(\d+)", rf"Head: ({_m.REVIEW_SHA})")
    fields = [_m.re.fullmatch(pat, line, _m.re.ASCII) for pat, line in zip(pats, lines[1:3])]
    net = _m.re.fullmatch(r"Net value: (.+)", lines[-2])
    if not all(fields) or not net:
        return None
    n, head = (m.group(1) for m in fields)
    kind, start = header_end(lines)  # start: the first line after the header, where the Grant line or a round begins
    if kind is None or net.group(1) not in REVIEW_NETS or start > len(lines) - 2:
        return None
    tail = 2  # the rounds stop before Net value and the CI line
    g = _m.re.fullmatch(r"Grant: (.*)", lines[start], _m.re.ASCII) if len(lines) - tail > start else None
    bound = grant_pr(g.group(1)) if g else None
    grant = g.group(1) if bound and bound[0] == int(n) else None  # a malformed or foreign Grant line falls through to the round loop, which refuses it
    ceiling = _m.REVIEW_LAST_ROUND + bool(grant)
    rounds, last, fix = [], 0, None
    for line in lines[start + bool(grant):-tail]:
        if fix:  # nothing follows the Fix check line
            return None
        f = _m.re.fullmatch(rf"Fix check: ({_m.REVIEW_SHA}), ({_m.REVIEW_ROLES[0]}), ({REVIEW_MODEL}), ({'|'.join(REVIEW_FIX_VERDICTS)})", line, _m.re.ASCII)
        if f:
            if f.group(1) == head:  # the fix diff would be empty
                return None
            fix = f.group(1, 2, 3, 4)
            continue
        m = _m.re.fullmatch(REVIEW_ROUND_LINE, line, _m.re.ASCII)
        if not m:
            return None
        i = int(m.group(1))
        if (i not in (last, last + 1) and not (last == 0 and i == _m.REVIEW_LAST_ROUND)) or i < 1 or i > ceiling:  # a record may open at REVIEW_LAST_ROUND when a failed second round stands behind it; the CLI reads that chain (round_three_refusal)
            return None
        rounds.append((i, *m.group(2, 3, 4)))
        last = i
    if grant and last != ceiling:  # a grant that holds no granted round is not a record
        return None
    return {"n": int(n), "head": head, "kind": kind, "rounds": rounds, "net": net.group(1), "fix": fix, "grant": grant}

def unparsed_cause(text):
    """-> why parse_review(text) is None, as one phrase naming the offending line or the missing field, for a comment that opens with the marker.
    It names one real break, checking in this order: the marker, the PR and Head fields, text after or before the CI line, the values, then the first
    line of the middle that is no Grant, Fix check or well-formed Round line. parse_review checks the CI line and the length
    before the fields, so on a record with two breaks the two may name different ones.
    A break it has no line for (rounds out of order, a skipped number, a misplaced optional line) gets the general phrase at the end."""
    lines = text.splitlines()
    if "---" in lines:
        lines = lines[:lines.index("---")]
    while lines and not lines[-1].strip():
        lines.pop()
    quote = lambda line: '"' + (line if len(line) <= 80 else line[:77] + "...") + '"'
    if not lines or lines[0] != _m.REVIEW_MARKER:
        return "the marker is not the whole first line"
    if len(lines) == 1:
        return "the record holds the marker and no field after it: the PR: line is missing"
    fields = (("PR", r"PR: #(\d+)"), ("Head", rf"Head: ({_m.REVIEW_SHA})"))
    for i, (label, pat) in enumerate(fields, 1):
        if i >= len(lines):
            return f"the {label}: line is missing"
        if not _m.re.fullmatch(pat, lines[i], _m.re.ASCII):
            return f"the {label}: line is missing or malformed (line {i + 1} reads {quote(lines[i])})"
    if lines[-1] != REVIEW_CI_LINE:
        if REVIEW_CI_LINE in lines:
            return f"text after the CI line: {quote(lines[lines.index(REVIEW_CI_LINE) + 1])}"
        return "the CI line is missing as the last line"
    if len(lines) < 5 or not _m.re.fullmatch(r"Net value: (.+)", lines[-2]):
        return f"text before the CI line, where the Net value: line belongs: {quote(lines[-2])}"
    kind, start = header_end(lines)
    if kind is None:
        return f"the Kind: value {quote(lines[3][6:])} is not one of {', '.join(sorted(REVIEW_KIND_READ))}"
    if lines[-2][11:] not in REVIEW_NETS:
        return f"the Net value: value {quote(lines[-2][11:])} is not one of {', '.join(sorted(REVIEW_NETS))}"
    known = (r"Grant: .*", r"Fix check: .*", REVIEW_ROUND_LINE)
    odd = next((l for l in lines[start:-2] if not any(_m.re.fullmatch(k, l, _m.re.ASCII) for k in known)), None)
    if odd is not None:
        return f"a line that is no Grant, Round or Fix check line: {quote(odd)}"
    return "a Grant, Round or Fix check line is malformed, out of order, or breaks a rule of the form"

def unparsed_note(body):
    """-> `comment <id> does not parse: <cause>` for the review record comment `body` that parse_review refuses (unparsed_cause gives the cause).
    The id is the one RecordBody carries; a body that carries none is named without it. The one home of the words, for merge --reviewed and the --confirm gate."""
    cid = getattr(body, "cid", None)
    return f"{'comment ' + str(cid) if cid is not None else 'a comment'} does not parse: {unparsed_cause(body)}"

def last_design_line(recs):
    """-> (round, verdict) of the last design-reviewer line, by position, in the newest of the parsed records `recs` (oldest first, None skipped) that holds
    one, else None. The one home of the walk back through records with no design reviewer line, for review_state's reader and the --review-record refusal."""
    for r in reversed([r for r in recs if r]):
        line = next(((i, v) for i, role, _, v in reversed(r["rounds"]) if role == _m.REVIEW_ROLES[1]), None)
        if line:
            return line
    return None

def failed_after_pass(recs, last):
    """-> whether a fix verifier failed after review had passed past its first round and short of the round `last` (no record holds it: a spent last
    round is another case), over the parsed records `recs` (oldest first, None skipped). A pass is
    a highest round past the first that is all PASS, or a PASS fix verifier once such a round is held, with no design reviewer FAIL or PARTIAL standing. Such a pull request
    owes no further round: the change goes into a new pull request, whose review starts over (decision hold-unsafe-after-round-3). The one home of that test."""
    if top_round(recs) >= last:
        return False
    held, passed = [], False
    for r in (r for r in recs if r):
        held.append(r)
        own = max((i for i, *_ in r["rounds"]), default=0)
        design = last_design_line(held)
        if (not design or design[1] == "PASS") and top_round(held) >= 2:
            by_round = own >= 2 and all(v == "PASS" for i, _, _, v in r["rounds"] if i == own)
            passed = passed or by_round or bool(r["fix"] and r["fix"][3] == "PASS")
        if passed and r["fix"] and r["fix"][3] == "FAIL":
            return True
    return False

def top_round(recs):
    """-> the highest round any of the parsed records `recs` holds (None skipped), or 0."""
    return max([0, *(i for r in recs if r for i, *_ in r["rounds"])])

def review_next_round(rec, earlier, last):
    """-> the round a record that is not done owes next: one past the highest round any of this pull request's records holds (`rec`, and `earlier`, the earlier
    parsed records, None entries skipped), or None when no round is left (`last` is the review row's last round) or a fix verifier failed after review had
    passed past its first round (failed_after_pass).
    The one home of "which round is next": review_state, pr_next_round and restart_remedies read it. A record with only a Fix check line stands on the rounds of the earlier ones."""
    seen = top_round((rec, *earlier))
    return seen + 1 if seen < last and not failed_after_pass((*earlier, rec), last) else None
