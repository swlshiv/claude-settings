"""The base-repair family of the merge tool (decision merge-split-by-family): whether a head holds or cleanly merges with its base, the push and revert of a claim, and which head a PR's checks prove.

merge/merge.py loads this file at its end, by path, as a new module for each copy of merge.py (`load_family`), so two copies of merge.py hold two copies of this code. It keeps each name here: `name = _hl.name`.
Each name that merge.py binds is read here as `_m.<name>` and never imported. `_m` is a view of that copy's own globals, set before this file runs. A patch of merge.<name> then reaches this code, and no copy reads another's names.
A name defined here is called here by its own name, so a test patches it as merge._hl.<name>; merge.py's own callers read the rebound merge.<name>.
This file never imports merge: under the guard the merge module is named merge_tool, so that import would load a second copy.
"""
_m = globals()["_m"]  # set by merge.py's load_family before this file runs; read as a global so that a static check sees it bound

def merge_read(wt, base_ref, sha):
    """-> (state, files) of the merge of `sha` into the tip of `base_ref` (merge_tree): "clean", "conflict" with its paths, or "unknown" with one
    line of why. A conflict that names no path is unknown, as is any error of the read: nothing is a refusal that was not read."""
    try:
        state, _tree, files = _m.merge_tree(wt, base_ref, sha)
    except Exception as e:  # a merge-tree that cannot start or finish is a read that could not run, whatever its class
        return "unknown", [f"the merge-tree read failed ({type(e).__name__}: {' '.join(str(e).split())[:200]})"]
    if state == "conflict" and not files:
        return "unknown", ["git merge-tree exited 1 and named no conflicted path"]
    return state, files

def holds_base(wt, base_ref, sha, raise_unread=False):
    """Rule M3 (decision merge-needs-current-base): a green head merges when it merges cleanly with the tip of `base_ref`, so it need not hold
    the tip. -> (None, None) when sha holds the tip; (None, why) when it does not but merge-tree reads the merge as clean; else (why not, None).
    The checks ran on sha, so a sha that lacks the tip was tested against an older base; a clean merge is the proof that the tip adds no clash.
    raise_unread: a read that could not run raises Unread with the same text, for a caller that keeps a claim on it."""
    held, cause = _m.ancestry(wt, base_ref, sha)
    if held:
        return None, None
    base = base_ref.split("/", 1)[-1]
    if held is None:
        text = f"cannot read whether {sha[:9]} holds {base_ref}, so the run cannot be proved current: {cause}. {_m.BASE_CITE}"
    else:
        c, tip = _m.git(wt, "rev-parse", base_ref)  # the one commit the merge is read against
        if c:
            state, files, tip = "unknown", [f"cannot read {base_ref}: {' '.join(tip.split())[:200]}"], base_ref
        else:
            state, files = merge_read(wt, tip, sha)
        if state == "clean":
            return None, f"{base_ref} has commits {sha[:9]} lacks, and the merge of the two is clean"
        if state == "conflict":
            try:
                kept = set(files) <= set(off_main_pages(wt, base_ref))
            except _m.Stop:
                kept = False
            return (f"{sha[:9]} does not hold {base_ref} at {tip[:9]}, and the merge of the two conflicts in {', '.join(files[:5])}"  # cut-ok: the cut is marked by "and more", and a clash refusal names enough files to start on; the pull request holds the whole list
                    f"{' and more' if len(files) > 5 else ''}. Merge {base} into the branch, push, and run again. "
                    f"{('Settle each conflict by `git rm ' + ' '.join(files) + '`: the .gitignore of ' + base_ref + ' lists those pages and ' + base_ref + ' holds none. ') if kept else ''}{_m.BASE_CITE}"), None
        text = f"cannot read whether {sha[:9]} merges cleanly with {base_ref} at {tip[:9]}, so the result is unknown: {files[0]}. {_m.BASE_CITE}"
    if raise_unread:
        raise _m.Unread(text)
    return text, None

def off_main_pages(wt, base_ref):
    """-> the pages of `RECORDS_PAGE` and `CATALOG_PAGE` that the root .gitignore at the tip of `base_ref` lists and the tip lacks: CI writes them to the branch `pages`, so a head
    must not hold one (the one reader of the line rule is hook_catalog `gitignore_lists`). [] when the tip has no .gitignore. A read that fails raises UnknownStop, never [].
    Cost: one `git ls-tree`, and one `git show` when the tip has a .gitignore."""
    pages = (_m.RECORDS_PAGE, _m.CATALOG_PAGE)
    c, names = _m.git(wt, "ls-tree", "--name-only", base_ref, "--", ".gitignore", *pages)
    if c:
        raise _m.UnknownStop(f"cannot read which pages {base_ref} holds, so the pages it keeps off main are unknown {_m.UNKNOWN_CITE}: {' '.join(names.split())[:200]}")
    held = names.split()
    if ".gitignore" not in held:
        return []
    c, text = _m.git(wt, "show", f"{base_ref}:.gitignore")
    if c:
        raise _m.UnknownStop(f"cannot read the .gitignore of {base_ref}, so the pages it keeps off main are unknown {_m.UNKNOWN_CITE}: {' '.join(text.split())[:200]}")
    return [p for p in pages if p not in held and _m.gitignore_lists(text, p)]

def push_branch(wt, branch, lease=None, cite="", source="HEAD"):
    """A plain push of `source` (HEAD by default; lane_lint passes its merge commit, which `wt` holds as an object). Never force: a moved branch refuses it, and nothing reaches origin.
    `lease`, a sha, makes it a force-with-lease push that lands only while origin still holds that sha: a batch rebuild is the one caller. `cite` ends the stop's text: that caller passes its own."""
    c, out = _m.git(wt, "push", "-q", *([f"--force-with-lease=refs/heads/{branch}:{lease}"] if lease else []), "origin", f"{source}:refs/heads/{branch}")
    if c:
        raise _m.Stop(f"the push of {branch} was refused. Nothing is on origin from this run. Run again.{' ' + cite if cite else ''}\n{out}")

def origin_head(root, branch):
    return _m.git(root, "ls-remote", "origin", f"refs/heads/{branch}")[1].split("\t")[0]

def revert_claim(root, wt, branch, claim_sha):
    """Revert only while the origin head is the claim commit. Else the claim commit can be gone."""
    if origin_head(root, branch) != claim_sha:
        _m.say(f"merge: origin {branch} is not the claim commit {claim_sha[:9]}. Nothing reverted. Run again.")
        return False
    cmd = f"git fetch origin {branch} && git checkout {branch} && git revert --no-edit {claim_sha} && git push origin {branch}"
    c, out = _m.git(wt, "revert", "--no-edit", claim_sha)
    if not c:
        c, out = _m.git(wt, "push", "-q", "origin", f"HEAD:refs/heads/{branch}")
    if c:
        _m.say(f"merge: the revert was refused. The claim stays on {branch}. Run:\n  {cmd}\n{out}")
        return False
    _m.say(f"merge: claim {claim_sha[:9]} reverted on {branch}.")
    return True

def base_merge_message(base, branch):
    """The message of a merge of origin/<base> into a lane branch: lane_lint's lint commit."""
    return f"Merge origin/{base} into {branch}"

def base_merge_commit(root, sha, base):
    """True when `sha` is a merge of the base into the branch: two parents, the second
    on origin/<base>, and a tree that is exactly git's clean merge of the two. An edited merge is a change the yes did not see. A read that fails is False."""
    c, row = _m.git(root, "rev-list", "--parents", "-n", "1", sha)
    parts = row.split()
    if c or len(parts) != 3 or _m.git(root, "merge-base", "--is-ancestor", parts[2], f"refs/remotes/origin/{base}")[0]:
        return False
    try:
        state, merged, _files = _m.merge_tree(root, parts[1], parts[2])
    except Exception:
        return False
    c, tree = _m.git(root, "rev-parse", f"{sha}^{{tree}}")
    return state == "clean" and not c and merged == tree.strip()

def heals_stale_page(root, base, path):
    """True when `base` is the default branch: there a clean merge of the base carries a run and a relayed yes (proven_head). A quiet read of
    the config on origin; a config that cannot be read is False, so the relayed yes keeps the narrow form."""
    with _m.contextlib.redirect_stdout(_m.io.StringIO()):
        try:
            cfg = _m.load_config(root, base, path, " " + _m.RECORDS_CITE)
        except _m.Stop:
            return False
    return base == cfg["defaultBranch"]

def proven_head(root, live, base, merges=None, claims=False, until=None):
    """The one reader of which head a PR's checks prove. Walk first parents down from `live` over this tool's own commits only, and return the commit under them, or
    `live` when none sits on top: where `merges()` is true, a merge of `base` that is git's clean merge of its parents (base_merge_commit). `claims`: a Record-claim
    commit and its revert count too, for a relayed yes (relayed_head_holds), which binds to a head and needs no run; the checks of a claim commit are its own, so
    confirm leaves `claims` off. Any other commit ends the walk: a lane commit, an edited merge, a merge of a commit the base never got. `until`: stop at that sha
    (the relayed head). `merges` is called at each merge commit, and the base is fetched at the first, once. Stacked clean merges of the base all carry, so a busy
    base never forces a second full run (decision merge-needs-current-base, rule d). A read that fails ends the walk at that commit, so the head counts as
    unproven, never as carried. Cost: one `git log` per commit walked."""
    base_read = []  # the one fetch of the base, made when a merge commit needs it

    def base_merge(sha):
        if not (base and merges and merges()):
            return False
        if not base_read:
            base_read.append(not _m.git(root, "fetch", "-q", "origin", f"+refs/heads/{base}:refs/remotes/origin/{base}")[0])
        if base_read[0] and base_merge_commit(root, sha, base):
            return True
        return False

    sha = live
    while sha != until:
        c, row = _m.git(root, "log", "-1", "--format=%P%x09%s%x09%(trailers:key=Record-claim,valueonly,separator=%x2C)", sha)
        parents, subject, ids = (row.split("\t") + ["", ""])[:3]
        parents = parents.split()
        if c or not parents:
            return sha
        if not ((claims and (ids.strip() or subject.startswith('Revert "Claim record numbers"'))) or (len(parents) == 2 and base_merge(sha))):
            return sha
        sha = parents[0]
    return sha

def relayed_head_holds(root, branch, relayed, live, base=None, heals=None):
    """True when the live head is the head a relayed yes named, or sits on it with only this tool's own commits between (proven_head, with claims): a Record-claim
    commit, its revert, or, where `heals()` is true, a clean merge of `base` (heals_stale_page). Under any other setting a merge of the base moves the head. The walk follows
    first parents, so the base's own commits behind a merge are not read. The branch is fetched for the commits; the base only when a merge commit is met.
    A fetch or a log that fails, or a live head the fetch did not read, counts as a head that moved: the yes needs no more than a refusal."""
    if live == relayed:
        return True
    c, out = _m.git(root, "fetch", "-q", "origin", f"refs/heads/{branch}")
    if c or _m.git(root, "rev-parse", "FETCH_HEAD")[1].strip() != live:
        return False
    return proven_head(root, live, base, heals, claims=True, until=relayed) == relayed

