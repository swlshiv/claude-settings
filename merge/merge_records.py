"""The records family of the merge tool (decision merge-split-by-family): the record claim, its commit and the reads of a claim commit.

merge/merge.py loads this file at its end, by path, as a new module for each copy of merge.py (`load_family`), so two copies of merge.py hold two copies of this code. It keeps each name here: `name = _rc.name`.
Each name that merge.py binds is read here as `_m.<name>` and never imported. `_m` is a view of that copy's own globals, set before this file runs. A patch of merge.<name> then reaches this code, and no copy reads another's names.
A name defined here is called here by its own name, so a test patches it as merge._rc.<name>; merge.py's own callers read the rebound merge.<name>. node_stamp is the exception: tests patch it on merge, so it is read here as `_m.node_stamp` too.
This file never imports merge: under the guard the merge module is named merge_tool, so that import would load a second copy.
"""
_m = globals()["_m"]  # set by merge.py's load_family before this file runs; read as a global so that a static check sees it bound

def node_stamp(wt, cfgrel, mode, base):  # cfgrel: relative to wt, or absolute
    # GITHUB_REF and GITHUB_BASE_REF name the runner's checkout, not this worktree. stamp would read them as the worktree's branch.
    env = {k: v for k, v in _m.os.environ.items() if k not in ("GITHUB_REF", "GITHUB_BASE_REF")}
    return _m.sh(["node", _m.STAMP, f"--{mode}", "--base", base, "--config", _m.os.path.join(wt, cfgrel), "--root", wt], env=env)  # glossary-ok: the stamp tool in actions/stamp, a name moved unchanged, not a Verified line

def stamp_stop(what, out):
    """One line for a stamp.mjs failure: the reason, and the file that keeps the full output. Never a stack trace."""
    fd, log = _m.tempfile.mkstemp(prefix="merge-stamp-", suffix=".log")  # glossary-ok: the stamp tool in actions/stamp, a name moved unchanged, not a Verified line
    with _m.os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(out)
    lines = [l.strip() for l in out.splitlines() if l.strip()]
    errs = [l for l in lines if _m.re.match(r"(\w*Error|UNKNOWN|stamp)\b", l)]
    reason = errs[-1] if errs else lines[0] if lines else "no output"
    return _m.Stop(f"{what}: {reason} (full output: {log})")

def base_stamp(wt, cfgrel, base_ref):
    """-> (text, kinds) of the stamp config as the base branch holds it, never the pull request's tree (ios-adblock #28);
    (None, None) when the base has no config or no stamp kinds. The one read of it: base_stamp_config and claim_only call it."""
    c, listed = _m.git(wt, "ls-tree", "--name-only", base_ref, "--", cfgrel)
    if c:  # an unreadable base is not an absent file
        raise _m.Unread(f"cannot read {base_ref} to look for {cfgrel} {_m.STAMP_CFG_CITE}: {listed}")  # glossary-ok: the stamp tool in actions/stamp, a name moved unchanged, not a Verified line
    if not listed:
        return None, None
    try:
        c, text = _m.git(wt, "show", f"{base_ref}:{cfgrel}")
        if c:
            raise _m.Unread(f"cannot read {cfgrel} on {base_ref} {_m.STAMP_CFG_CITE}: {text}")  # glossary-ok: the stamp tool in actions/stamp, a name moved unchanged, not a Verified line
        kinds = _m.json.loads(text).get("kinds")
    except (ValueError, AttributeError) as e:
        raise _m.Stop(f"cannot read the config {cfgrel} on {base_ref} {_m.STAMP_CFG_CITE}: {e}")  # glossary-ok: the stamp tool in actions/stamp, a name moved unchanged, not a Verified line
    return (text, kinds) if kinds else (None, None)

def base_stamp_config(wt, tmp, cfgrel, base_ref):
    """The stamp config of base_stamp as a file path outside the worktree, or None when the base has no config or no stamp kinds."""
    text, kinds = base_stamp(wt, cfgrel, base_ref)
    if not kinds:
        return None
    path = _m.os.path.join(tmp, "base-stamp.json")  # glossary-ok: the stamp tool in actions/stamp, a name moved unchanged, not a Verified line
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path

def head_claim(wt, rev="HEAD"):
    """The Record-claim ids on the last commit of `rev` (HEAD by default), or ''."""
    return _m.git(wt, "log", "-1", "--format=%(trailers:key=Record-claim,valueonly)", rev)[1].strip()

def claim_only(root, cfgrel, base, linted, live):
    """True when `linted` is an ancestor of `live` and each commit after it is a claim. A claim has one parent, a Record-claim
    trailer (head_claim), and only record files touched; a record file is a direct child of a stamp kind's folder that matches its filePattern, or the
    records page. Any other commit is False, and so is every claim when the base holds no stamp kinds. Any other read that fails is False. Commits come
    from the clone, so the caller fetches the branch first."""
    try:
        _, kinds = base_stamp(root, cfgrel, f"origin/{base}")
    except _m.Stop:
        return False
    kinds = kinds or []  # a base with no stamp kinds claims nothing
    if _m.git(root, "merge-base", "--is-ancestor", linted, live)[0]:
        return False
    c, rows = _m.git(root, "rev-list", "--parents", f"{linted}..{live}")
    if c or not rows.strip():
        return False

    def is_record(path):
        folder, _, name = path.rpartition("/")
        return path == _m.RECORDS_PAGE or any(folder == k.get("folder") and _m.fnmatch.fnmatch(name, k.get("filePattern", "*.md")) for k in kinds)
    for row in rows.splitlines():
        sha, *parents = row.split()
        c, files = _m.git(root, "diff-tree", "--no-commit-id", "--name-only", "-r", sha)
        if not kinds or len(parents) != 1 or c or not head_claim(root, sha) or not all(is_record(f) for f in files.splitlines()):  # no kinds: no claim to carry
            return False
    return True

_CLAIM_COMMAND = "node actions/stamp/" + _m.os.path.basename(_m.STAMP) + " --claim"  # the claim's command, as node_stamp starts it; glossary-ok: STAMP is the existing constant for the tool path
VERIFIED_CLAIM = f"Verified: {_CLAIM_COMMAND} -> exited 0"  # do_claim ran before the commit, and raises Stop on a nonzero exit

def head_under_claims(wt, cfgrel, base, sha):
    """The commit under the claim commits at the top of `sha`, or `sha` itself when none is there. A claim commit is claim_only's: one
    parent, a Record-claim trailer, record files alone. The second confirm of a claim reads a head one claim above the one a cited run was made on."""
    while True:
        if not head_claim(wt, sha):
            return sha
        c, row = _m.git(wt, "rev-list", "--parents", "-n", "1", sha)
        parts = row.split()
        if c or len(parts) != 2 or not claim_only(wt, cfgrel, base, parts[1], sha):
            return sha
        sha = parts[1]

def claim_under_head(wt, base_ref):
    """The sha of a claim this branch holds below its head (a merge commit sits on it), or None. A claim a later revert undid is not held."""
    c, out = _m.git(wt, "log", "--format=%H%x09%s%x09%(trailers:key=Record-claim,valueonly,separator=%x2C)", f"{base_ref}..HEAD")
    for line in out.splitlines() if not c else ():
        sha, subject, ids = (line.split("\t") + ["", ""])[:3]
        if subject.startswith('Revert "Claim record numbers"'):
            return None
        if ids.strip():
            return sha
    return None

def own_claim(wt, cfgrel, base):
    """The trailer ids when HEAD is this tool's claim and each number is still free, else None."""
    ids = head_claim(wt)
    if not ids or not cfgrel:
        return None
    c, out = _m.node_stamp(wt, cfgrel, "check", base)  # glossary-ok: the stamp tool in actions/stamp, a name moved unchanged, not a Verified line
    return None if c or "UNKNOWN:" in out else ids  # UNKNOWN is a failure: it exits 0 outside Actions

def do_claim(wt, cfgrel, base):
    """Run the claim in the worktree. -> the Record-claim line, or None when nothing was claimed.

    sh() joins stdout+stderr (see sh() above), so a regenerate step's npm warn/notice lines on
    stderr can land after the trailer. Scan every line for the one starting "Record-claim: "
    instead of assuming it is the last line. Two such lines is a signal we don't understand: refuse
    rather than guess which one is real."""
    c, out = _m.node_stamp(wt, cfgrel, "claim", base)  # glossary-ok: the stamp tool in actions/stamp, a name moved unchanged, not a Verified line
    if c:
        raise stamp_stop("the claim was refused. Nothing is on origin " + _m.STAMP_RUN_CITE, out)  # glossary-ok: the stamp tool in actions/stamp, a name moved unchanged, not a Verified line
    claims = [l for l in out.splitlines() if l.startswith("Record-claim: ")]
    if len(claims) > 1:
        raise _m.Stop("the claim printed more than one Record-claim line. Refusing to guess which is real. " + _m.STAMP_RUN_CITE + "\n" + out)  # glossary-ok: the stamp tool in actions/stamp, a name moved unchanged, not a Verified line
    return claims[0] if claims else None

def identity(wt):
    return [] if _m.git(wt, "config", "user.email")[1] and _m.git(wt, "config", "user.name")[1] else ["-c", "user.name=merge", "-c", "user.email=merge@localhost"]  # a runner has no identity

def commit_claim(wt, trailer):
    """One commit for the claim do_claim left in the worktree. -> its sha."""
    _m.git(wt, "add", "-A")
    # One last paragraph holds each trailer, so git reads Record-claim beside the Verified line (lint/check_red_run.py).
    c, out = _m.git(wt, *identity(wt), "commit", "-q", "-m", "Claim record numbers", "-m", trailer + "\n" + VERIFIED_CLAIM)
    if c:
        raise _m.Stop("cannot commit the claim " + _m.STAMP_RUN_CITE + ": " + out)  # glossary-ok: the stamp tool in actions/stamp, a name moved unchanged, not a Verified line
    return _m.git(wt, "rev-parse", "HEAD")[1]
