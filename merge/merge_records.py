"""The records family of the merge tool (decision merge-split-by-family): the record claim, the generated pages and their proofs, and the rebuild before a push.

merge/merge.py loads this file at its end, by path, as a new module for each copy of merge.py (`load_family`), so two copies of merge.py hold two copies of this code. It keeps each name here: `name = _rc.name`.
Each name that merge.py binds is read here as `_m.<name>` and never imported. `_m` is a view of that copy's own globals, set before this file runs. A patch of merge.<name> then reaches this code, and no copy reads another's names.
A name defined here is called here by its own name, so a test patches it as merge._rc.<name>; merge.py's own callers read the rebound merge.<name>. rebuild_records, node_stamp and run_records are the exception: tests patch them on merge, so they are read here as `_m.<name>` too.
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
    """True when `linted` is an ancestor of `live` and each commit after it is a claim or a records-page commit. A claim has one parent, a Record-claim
    trailer (head_claim), and only record files touched; a record file is a direct child of a stamp kind's folder that matches its filePattern, or the
    records page. A page commit is page_only's: one parent, the subject PAGE_SUBJECT, generated pages alone (the records page, the catalog, concept pages). The merge tool pushes one after
    review when the page goes stale, so it moves the head by nothing a record or a lint read. That holds only for a page the generator wrote, so a
    page-only commit counts when page_is_generated proves it, and is False when the page differs (a hand edit is a change a review must see, never a
    carry). A generator that cannot run raises Stop (unknown), never True: the callers keep it at stale or unknown, never done. Any other commit is
    False, and so is every claim when the base holds no stamp kinds. Any other read that fails is False. Commits come from the clone, so the caller fetches the branch first.
    Cost: per page-only commit one `git diff-tree` and one proof (page_is_generated). A records-only commit: one temporary worktree, one `git show` and one records-only generator
    run (median 0.56 s, n=5, on a real tool records-page commit). A commit that touches the catalog: the plain generator; one that touches a concept page: the concept probe; the time of each proof is
    unmeasured (about 15 s, about 14 s and about 29 s for both are one page-write timing each, the PC, Dec 3, 2026, not proof times). A walk proves each such commit once and keeps no cache. A relayed-yes
    confirm on the default base with a proof needed proves the same top commit at least four times (the relayed-head check in `main`, `relayed_head_holds` in `confirm`, head_under_claims, proven_head); three under
    `merge.requiredChecks` "none" (the proven_head call is skipped) or on a non-default base (head_under_claims is skipped); clean_merges_after adds one more. The total is unmeasured."""
    try:
        _, kinds = base_stamp(root, cfgrel, f"origin/{base}")
    except _m.Stop:
        return False
    kinds = kinds or []  # a base with no stamp kinds claims nothing, but its page commits still carry: a repo that stamps no record gets the same page commit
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
        if page_only(root, sha):  # page_only reads the one-parent, subject and records-page-alone rules itself
            if page_is_generated(root, sha):  # the generator, never the subject line, proves a records page: a hand edit under the subject is no carry
                continue
            return False  # a page commit is never a claim either: it has no Record-claim trailer to read
        c, files = _m.git(root, "diff-tree", "--no-commit-id", "--name-only", "-r", sha)
        if not kinds or len(parents) != 1 or c or not head_claim(root, sha) or not all(is_record(f) for f in files.splitlines()):  # no kinds: no claim to carry, a page commit only
            return False
    return True

PAGE_SUBJECT = "Rebuild the records page"  # the subject of a page-only commit (commit_claim with no trailer)
GENERATOR_REL = "lint/" + _m.os.path.basename(_m.RECORDS)  # where a head keeps its own copy of the generator
_GENERATOR = "python3 " + GENERATOR_REL + " --records-only"  # the records generator's command, as run_records starts it, without the tool's own path
_CLAIM_COMMAND = "node actions/stamp/" + _m.os.path.basename(_m.STAMP) + " --claim"  # the claim's command, as node_stamp starts it; glossary-ok: STAMP is the existing constant for the tool path
VERIFIED_CLAIM = f"Verified: {_CLAIM_COMMAND}; {_GENERATOR} -> both exited 0"  # do_claim and rebuild_records ran before the commit, and each raises Stop on a nonzero exit
VERIFIED_PAGE = f"Verified: {_GENERATOR} -> exited 0 and changed the records page"  # a page-only commit exists only when rebuild_records changed the tree
_CATALOG_GENERATOR = "python3 " + GENERATOR_REL  # the plain run rebuild_pages starts for the catalog
VERIFIED_PAGES = "Verified: {ran} -> each exited 0 and the tree changed"  # the ready pass's commit exists only when rebuild_pages changed the tree; {ran} lists the generator runs of that pass
VERIFIED_BASE_PAGE = "Verified: git show {ref}:" + _m.RECORDS_PAGE + " -> the page was taken from the base byte for byte"  # take_base_page's commit: the page is the base's, not the generator's; {ref} is the base ref

def beyond_records(rel):
    """True for a generated page other than the records page: the catalog or a concept page, the pages a hand edit may not carry (page_only `proven`, page_is_generated)."""
    return _m.is_generated_page(rel) and rel != _m.RECORDS_PAGE

def page_only(wt, sha, strict=False, proven=False, generated=False):
    """-> the parent of `sha` when it is a page-only commit: one parent, the subject PAGE_SUBJECT, and only generated pages changed (is_generated_page:
    the records page, the catalog, a concept page; owner, 01:38 CST Dec 4, 2026). Else None, a read that fails too. A lane resumes a claim by
    pushing one when the page goes stale, so it is no move of the head. `strict`: a read that
    fails raises Stop (unknown) instead, for the carry of a review record, which must never read a commit it could not see as no page commit.
    `proven`: a commit that touches the catalog or a concept page is page-only only when page_is_generated proves it, the one home of that proof
    for the walks that carry a commit by its shape (head_under_claims, proven_head); a proof that cannot run is None, or Stop under `strict`. A commit of the
    records page alone is not proved here: claim_only and clean_merges_after prove every page commit themselves, while head_under_claims and proven_head carry it by its shape, so a
    hand-edited records page under the page subject still carries in those two (note hand-edited-records-page-carries).
    `generated` (with `proven`): the records page alone is proved too, so only a page commit that is the generator's own output counts. proven_head passes it for the draft step, which hands a green draft run to the commit above it.
    Cost: one `git log` and one `git diff-tree`; with `proven`, a commit that touches the catalog or a concept page also pays one page_is_generated proof, and each caller pays it again for the
    same commit: no cache (a proof's time is unmeasured; about 15 s and about 14 s are one write timing each of the catalog run and the concept run, the PC, Dec 3, 2026)."""
    def fail(what, out):
        if strict:
            raise _m.Stop(f"cannot read {what} of {sha[:9]} to tell whether it is a records-page commit: {' '.join(out.split())[:200]} " + _m.REVIEW_CITE)
        return None
    c, row = _m.git(wt, "log", "-1", "--format=%P%x09%s", sha)
    if c:
        return fail("the commit", row)
    parents, _, subject = row.partition("\t")
    if len(parents.split()) != 1 or subject.strip() != PAGE_SUBJECT:
        return None
    c, files = _m.git(wt, "diff-tree", "--no-commit-id", "--name-only", "-r", sha)
    if c:
        return fail("the files", files)
    names = files.split()
    if not (names and all(_m.is_generated_page(f) for f in names)):
        return None
    if proven and (generated or any(beyond_records(f) for f in names)):
        try:
            if not page_is_generated(wt, sha):
                return None
        except _m.Stop:
            if strict:
                raise
            return None
    return parents.strip()

PAGE_CLEANUP_SECONDS = 20  # the budget of the temporary tree's removal, its own: the read's deadline may be spent when the removal runs

def committed_page(root, sha, rel):
    """-> the bytes of `rel` at `sha`, or None when the commit deletes it. A read that fails raises Stop (unknown)."""
    c, committed = _m.sh(["git", "-C", root, "show", f"{sha}:{rel}"], raw=True)
    if c:
        c, listed = _m.git(root, "ls-tree", "--name-only", sha, "--", rel)
        if c:
            raise _m.Stop(f"cannot read {rel} of {sha[:9]}: {' '.join(listed.split())[:200]} " + _m.REVIEW_CITE)
        if listed.strip():
            raise _m.Stop(f"cannot read {rel} of {sha[:9]} " + _m.REVIEW_CITE)
        return None  # the commit deletes the page: the generator still runs, and a page it writes is not the commit's
    return committed

def pages_generated(root, sha, pages):
    """True when each page of `pages` (records page or catalog) committed at `sha` is what the generator writes for its tree, byte for byte. On a temporary
    worktree at `sha` each page is removed first and the generator must write it back. The records page alone runs the records-only mode; the
    catalog needs the plain run, which writes both. A generator that writes no page for one raises Stop (unknown). The tree is removed on every path."""
    tmp, wt = _m.add_worktree(root, sha)
    try:
        committed = {rel: committed_page(root, sha, rel) for rel in pages}
        for rel in pages:
            page = _m.os.path.join(wt, *rel.split("/"))
            if _m.os.path.exists(page):
                _m.os.remove(page)  # a stale copy must not stand in for the generator's own write
        if pages == [_m.RECORDS_PAGE]:
            _m.run_records(wt)
        else:
            _m.run_records(wt, (), "the catalog")
        same = True
        for rel in pages:
            page = _m.os.path.join(wt, *rel.split("/"))
            if not _m.os.path.isfile(page):
                raise _m.Stop(f"the generator wrote no {rel} for {sha[:9]}, so the page commit is not proved " + _m.REVIEW_CITE)
            with open(page, "rb") as f:
                same = same and f.read() == committed[rel]
        return same
    finally:
        try:
            with _m.shared_deadline(PAGE_CLEANUP_SECONDS):
                _m.drop_worktree(root, tmp, wt)
        except (_m.subprocess.TimeoutExpired, OSError):
            _m.shutil.rmtree(tmp, ignore_errors=True)

def concepts_generated(root, sha, parent, pages, upstream="origin/main"):
    """True when each concept page of `pages` at `sha` is its parent's page with only the generated block rebuilt. Two reads, both needed: the text
    outside the block equals `parent`'s byte for byte (a line added or changed there is a hand edit; concept_regenerated alone refuses only a lost
    line), and check_silent_undo concept_regenerated, the one home of the block's proof (the recorded commits descend, the block is the render).
    `--concepts --check` would pass a hand edit outside the block, so it is no proof. A read that cannot run is False, an unreadable git read Stop."""
    _m.sys.path.insert(0, _m.os.path.join(_m.os.path.dirname(_m.os.path.abspath(__file__)), "..", "lint"))
    import check_silent_undo as undo
    for rel in pages:
        old, new = (committed_page(root, rev, rel) for rev in (parent, sha))
        if old is None or new is None:
            return False
        try:
            if _m.text_outside_block(old.decode("utf-8")) != _m.text_outside_block(new.decode("utf-8")):
                return False
        except Exception:  # a page with no block pair, or not UTF-8, is no generated page
            return False
    try:
        return undo.concept_regenerated(root, upstream, parent, sha, set(pages)) == set(pages)  # no `tool`: the generator is upstream's own, else the check's sibling in lint/
    except undo.Unknown as e:
        raise _m.Stop(f"cannot read the concept pages of {sha[:9]} to prove them: {' '.join(str(e).split())[:200]} " + _m.REVIEW_CITE)

def page_is_generated(root, sha):
    """True when each generated page the commit `sha` touches is what the generator writes, and False when one differs or `sha` deletes it. Only the
    pages the commit touches are proved, so a records-only commit keeps its one records-only run. The records page and the catalog are proved byte for
    byte (pages_generated, the proof lint/check_silent_undo.py generated_page makes); a concept page by its block plus the text outside it
    (concepts_generated). A commit that holds another file beside generated pages is False when it touches the catalog or a concept page; otherwise it is read as a records-page
    commit, the proof this function first made (check_stable_readers asks it of any head). A generator that is
    missing, exits nonzero, or writes no page, a commit read that fails, and a tree that cannot be made raise Stop (unknown), never True.
    A commit that deletes a page is False once the generator has written one, Stop when it writes none.
    Cost: a records-only commit makes one `git diff-tree`, one worktree add and remove, one `git show` (plus one `git ls-tree` when the page is not in `sha`),
    and one generator run. A catalog commit runs the plain generator instead (about 15 s on the PC, Dec 3, 2026: one timing of that run as a write). A concept commit runs the probe of
    concept_regenerated and no worktree of its own (its time is unmeasured; about 14 s is one timing of the concept write)."""
    c, files = _m.git(root, "diff-tree", "--no-commit-id", "--name-only", "-r", sha)
    if c:
        raise _m.Stop(f"cannot read the files of {sha[:9]} to prove its pages: {' '.join(files.split())[:200]} " + _m.REVIEW_CITE)
    names = files.split()
    if names and all(_m.is_generated_page(f) for f in names):
        touched = names
    elif any(beyond_records(f) for f in names):
        return False  # a generated page mixed with another file is no page commit: the records-page fallback must not stand in for the catalog or a concept page
    else:
        touched = [_m.RECORDS_PAGE]  # a commit with any other file is no page commit: the records page, as this function always proved
    whole = [f for f in touched if f in _m.GENERATED_PAGES]
    concepts = [f for f in touched if _m.is_concept_page(f)]
    if whole and not pages_generated(root, sha, whole):
        return False
    if concepts:
        c, row = _m.git(root, "rev-list", "--parents", "-n", "1", sha)  # `names` is empty for a merge or a root commit (diff-tree shows no merge diff), so `sha` has one parent here
        if c:
            return False
        return concepts_generated(root, sha, row.split()[1], concepts)
    return True

def head_under_claims(wt, cfgrel, base, sha):
    """The commit under the claim and page-only commits at the top of `sha`, or `sha` itself when none is there. A claim commit is claim_only's: one
    parent, a Record-claim trailer, record files alone; a page-only commit is page_only's, proved (`proven`) when it touches the catalog or a concept page.
    The second confirm of a claim reads a head one claim above the one a cited run was made on.
    Cost: one `page_only` read per commit walked, and for each catalog or concept page commit one proof (page_is_generated). A records-only commit is carried by its shape, with no proof: the walk reads its
    subject and files, never the page's bytes. A relayed-yes confirm walks the same top commit at least four times with no cache between the walks (the relayed-head check in `main`, `relayed_head_holds` in `confirm`,
    this function, proven_head), and clean_merges_after adds one more when it carries a review record or a lint; the total is unmeasured, and so is a proof's time (about 15 s and about 14 s are one write timing each of the catalog run and the concept run, the PC, Dec 3, 2026)."""
    while True:
        if not head_claim(wt, sha):
            parent = page_only(wt, sha, proven=True)
            if not parent:
                return sha
            sha = parent
            continue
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

def commit_claim(wt, trailer, verified=None, pages=None, ran=None, env=None):
    """One commit for the claim and the rebuilt records page. No trailer: the page alone. `verified`: the Verified line of a page-only commit whose page is not
    the generator's output (take_base_page), so the commit keeps PAGE_SUBJECT, which page_only reads, and carries no Drops-lines line: the rebuilt page that follows it has one.
    `pages`: the paths rebuild_pages changed, for the ready pass's one commit. It carries a Drops-lines line for the records page and for the catalog when it holds them,
    and the pass's own Verified line, which names the generator commands `ran` (rebuild_pages' second result) and no other. None, or the records page alone: the line of old.
    `env`: the environment of the commit, for a caller whose commit must repeat (merge_dates); None takes the clock."""
    _m.git(wt, "add", "-A")
    # One last paragraph holds each trailer, so git reads Record-claim and Drops-lines beside the Verified line (lint/check_red_run.py).
    drops = [f"Drops-lines: {p} -- a generated page, rebuilt by the generator" for p in (pages or [_m.RECORDS_PAGE]) if p in _m.GENERATED_PAGES]  # the silent-undo check reads a rebuilt whole page as generated
    verified_pages = VERIFIED_PAGE if pages in (None, [_m.RECORDS_PAGE]) else VERIFIED_PAGES.format(ran="; ".join(ran or [_GENERATOR]))
    msg = ["-m", "Claim record numbers", "-m", trailer + "\n" + VERIFIED_CLAIM] if trailer else ["-m", PAGE_SUBJECT, "-m", verified] if verified else ["-m", PAGE_SUBJECT,
           "-m", "\n".join(drops + [verified_pages])]
    c, out = _m.sh(["git", "-C", wt, *identity(wt), "commit", "-q", *msg], env=env)
    if c:
        raise _m.Stop("cannot commit the claim " + _m.STAMP_RUN_CITE + ": " + out)  # glossary-ok: the stamp tool in actions/stamp, a name moved unchanged, not a Verified line
    return _m.git(wt, "rev-parse", "HEAD")[1]

def rebuild_records(wt):
    """Run the records generator on the worktree: `python3 <RECORDS> --root <wt> --records-only`, nothing else. -> True when it changed a file.
    The tree hash before and after is the proof: `git add -A` first, so the claim's own edits are not the generator's."""
    def tree():
        _m.git(wt, "add", "-A")
        return _m.git(wt, "write-tree")[1]
    before = tree()
    _m.run_records(wt)
    return tree() != before

def tracked_pages(wt):
    """-> the generated pages the head of `wt` tracks other than the records page: docs/catalog.md when it is tracked, and each tracked concept page. A read
    that fails raises Stop (nothing was pushed), never an empty list: an unread head would skip a rebuild the repo wants."""
    c, out = _m.git(wt, "ls-tree", "-r", "--name-only", "HEAD", "--", _m.CATALOG_PAGE, _m.CONCEPTS_DIR)
    if c:
        raise _m.Stop(f"cannot read which generated pages the head tracks, so nothing was pushed {_m.RECORDS_CITE}: {' '.join(out.split())[:200]}")
    return [f for f in out.split() if beyond_records(f)]

def pages_dropped_by_base(wt, base):
    """-> the generated pages (the records page, the catalog, each concept page) that the head of `wt` tracks, that origin/<base> does not, and that the merge base of the two did: pages the base dropped
    after the lane was cut, sorted. A page the lane itself adds is not one: the base never had it. Neither the ready pass (rebuild_pages) nor a confirm's heal rebuilds a dropped page, since a rebuild would commit a page the
    base no longer has. A read of a tree that fails, and a head with no merge base with the base, raise Stop (nothing was pushed), never an empty answer: an unread base must not read as one that kept the page.
    Cost: up to three `git ls-tree` reads and one `git merge-base`."""
    def tracked(ref, who):
        c, out = _m.git(wt, "ls-tree", "-r", "--name-only", ref, "--", _m.RECORDS_PAGE, _m.CATALOG_PAGE, _m.CONCEPTS_DIR)
        if c:
            raise _m.Stop(f"cannot read which generated pages {who} tracks, so nothing was pushed {_m.RECORDS_CITE}: {' '.join(out.split())[:200]}")
        return {f for f in out.split() if _m.is_generated_page(f)}
    gone = tracked("HEAD", "the head") - tracked(f"origin/{base}", f"origin/{base}")
    if not gone:
        return []
    c, fork = _m.git(wt, "merge-base", "HEAD", f"origin/{base}")
    if c or not fork:
        raise _m.Stop(f"cannot read the merge base of the head and origin/{base}, so nothing was pushed {_m.RECORDS_CITE}: {' '.join(fork.split())[:200]}")
    return sorted(gone & tracked(fork, f"the merge base {fork[:9]}"))

def head_generator(wt):
    """-> the path of the head's own lint/hook_catalog.py in the worktree `wt`, or None when the head has none, so the tool's copy writes. The ready check
    "Hook catalog check" runs the head's copy, so the catalog must be written by it. The head's script runs here as it already runs in the ready checks."""
    own = _m.os.path.join(wt, *GENERATOR_REL.split("/"))
    return own if _m.os.path.isfile(own) else None

def rebuild_pages(wt, base=None):
    """The ready pass's rebuild: the catalog generator (the plain run) when the head tracks docs/catalog.md, then the records
    generator, on the worktree, and nothing else (decision records-index-at-merge, owner 01:38 CST Dec 4, 2026). The catalog is written by the head's own
    lint/hook_catalog.py when it has one, else by the tool's copy (head_generator), so the head's own "Hook catalog check" reads what the pass wrote. The records step is last and is always the tool's copy,
    so the records page is the tool's render even when the plain catalog run wrote it first. A kind the head does not track is skipped with no generator start: the pass never creates a repo's first catalog. It writes no concept page.
    -> (the paths the runs changed; the commands that ran as the Verified line lists them: `_GENERATOR` first and always, though its step runs last, then the catalog
    command only when it ran), ([], ran) when no run changed a file.
    The tree hash before and after is the proof, as in rebuild_records. Called from draft_step and ready_checks_while_waiting: not heal_page, not the ready confirm.
    `base`: a page the base dropped (pages_dropped_by_base) is not rebuilt: nothing is written or committed for it, and one line each says so. The plain run writes the records page too,
    a dropped one included, so each dropped page is put back as the head has it before the records step and the tree compare. A tree that cannot be read, or a page that cannot be put back, raises Stop.
    Cost: the records run and the catalog run (about 15 s on the PC, Dec 3, 2026), the last only when the head tracks it; with `base`, the reads of pages_dropped_by_base, and one `git checkout` per dropped page."""
    def tree():
        _m.git(wt, "add", "-A")
        return _m.git(wt, "write-tree")[1]
    before = tree()
    base_dropped = pages_dropped_by_base(wt, base) if base else []
    for rel in base_dropped:
        _m.say(f"merge: {rel} was dropped by origin/{base}, so the ready pass does not rebuild it.")
    ran = [] if _m.RECORDS_PAGE in base_dropped else [_GENERATOR]
    tracked = [f for f in tracked_pages(wt) if f not in base_dropped]
    own = head_generator(wt)

    def write(mode, what):
        _m.run_records(wt, mode, what, **({"generator": own} if own else {}))  # the tool's copy is run_records's default: a head with no copy of its own passes nothing extra
    if _m.CATALOG_PAGE in tracked:
        write((), "the catalog")
        ran.append(_CATALOG_GENERATOR)
    for rel in base_dropped:  # the plain run writes the records page, a dropped one too: it stays as the head has it
        c, out = _m.git(wt, "checkout", "HEAD", "--", rel)
        if c:
            raise _m.Stop(f"cannot put back {rel}, which origin/{base} dropped, so nothing was pushed {_m.RECORDS_CITE}: {' '.join(out.split())[:200]}")
    if _m.RECORDS_PAGE not in base_dropped:
        _m.rebuild_records(wt)  # the records step is rebuild_records's own, so its call is still the one the draft step made
    after = tree()
    if after == before:
        return [], ran
    c, out = _m.git(wt, "diff-tree", "--name-only", "-r", before, after)
    if c:
        raise _m.Stop(f"cannot tell which pages the rebuild changed, so nothing was pushed {_m.RECORDS_CITE}: {out}")
    return out.split(), ran

def run_records(wt, mode=("--records-only",), what="the records page", generator=None):
    """Run the generator on the worktree in `mode`, nothing else: the records-only mode by default, the plain run `()` (the catalog, and the records page
    with it). A generator that cannot start or exits nonzero raises Stop, naming `what` it could not rebuild. `generator`: the script to run, the head's own copy
    for the ready pass's catalog write (head_generator); None is the tool's copy, RECORDS, which every proof (pages_generated) uses. The one home of the run:
    rebuild_records and rebuild_pages (the tool's own rebuilds) and pages_generated (the proof of a page) all call it."""
    c, out = _m.sh([_m.sys.executable, generator or _m.RECORDS, "--root", wt, *mode])
    if c:
        why = "; ".join(l.strip() for l in out.splitlines() if l.strip()) or "no output"
        raise _m.Stop(f"{what} cannot be rebuilt, so nothing was pushed {_m.RECORDS_CITE}: {why}")

def conflicted(wt):
    """The paths a failed merge left in conflict. [] when git names none: the merge could not run, so nothing was read."""
    c, out = _m.git(wt, "diff", "--name-only", "--diff-filter=U")
    return [] if c else out.split()

def records_proof(wt, base_ref):
    """Merge base_ref into the worktree without a commit, run the generator, and say what the page needs.
    -> "fresh": the page on the head holds in the merge result. "stale": it would change, or only the page conflicted, so
    the merged tree needs a rebuild that no check has read. A conflict on any other file stops. The worktree is put back as it was."""
    c, out = _m.git(wt, *identity(wt), "merge", "--no-commit", "--no-ff", "-q", base_ref)
    try:
        if c:
            unmerged = conflicted(wt)
            if not unmerged:
                raise _m.Unread(f"the merge of {base_ref} could not run, so the records page cannot be proved fresh {_m.RECORDS_CITE}: {out}")
            if unmerged != [_m.RECORDS_PAGE]:
                raise _m.Stop(f"the head does not merge cleanly with {base_ref}, so the records page cannot be proved fresh {_m.RECORDS_CITE}: {out}")
            page = _m.os.path.join(wt, *_m.RECORDS_PAGE.split("/"))
            if _m.os.path.exists(page):
                _m.os.remove(page)  # the generator is the only thing that clears a conflict on the page: a page it does not write stays a conflict
            _m.rebuild_records(wt)  # the page is derived: rebuilt on the merged tree, it replaces both sides
            if not _m.os.path.exists(page):  # a repo with no record folders gets no generated page, so a hand-written one cannot be rebuilt
                raise _m.Stop(f"the records page {_m.RECORDS_PAGE} conflicts with {base_ref} and the generator writes no page for this repo, so nothing was merged. Resolve the page by hand on the branch. {_m.RECORDS_CITE}")
            return "stale"  # this read pushes nothing. A ready --confirm on the default base repairs a conflict on the page alone itself (heal_page, page_repair), from a read of its own
        return "stale" if _m.rebuild_records(wt) else "fresh"
    finally:
        _m.git(wt, "reset", "--hard", "-q", "HEAD")  # also ends a merge in progress
        _m.git(wt, "clean", "-fdq")
