"""The base-repair family of the merge tool (decision merge-split-by-family): whether a head holds or cleanly merges with its base, the records page repair commits, and which head a PR's checks prove.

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

def page_conflict_only(wt, base_ref, sha):
    """True when the merge of `sha` into the tip of `base_ref` conflicts on the records page and on no other path, or only on pages the base keeps off main (off_main_pages).
    Anything else is False: a clean merge, a conflict that names another path as well, a conflict that names no path, and a read that could not run. The mistake it stops: a
    conflict on a file that is not generated, healed by taking the base's side. GitHub's CONFLICTING flag names no path, so this read decides."""
    c, tip = _m.git(wt, "rev-parse", base_ref)
    if c:
        return False
    state, files = merge_read(wt, tip.strip(), sha)
    if state != "conflict":
        return False
    try:
        return files == [_m.RECORDS_PAGE] or set(files) <= set(off_main_pages(wt, base_ref))
    except _m.Stop:
        return False

def page_repair(wt, base_ref, info):
    """-> True when the pull request conflicts with the base on the records page alone, so a ready `--confirm` on the default base repairs it (heal_page, ruling 22e,
    decision records-index-at-merge). False when it does not conflict. A conflict on any other path, or one that could not be read, raises Stop: the CONFLICTING refusal.
    The head and the base tip are fetched by now (open_worktree), so the read is of the head the run holds."""
    if not _m.conflicting(info):
        return False
    if not page_conflict_only(wt, base_ref, info["head"]):
        raise _m.Stop(_m.CONFLICT_STOP)
    return True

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

def stale_page_remedy(n, claim=""):
    """The one text of the remedy for a stale records page on a ready PR, for `confirm` and `preview`. The session returns the
    PR to draft by its own route (route pr-draft-mcp-cloud). `claim`: the Record-claim the head holds, if any.
    The draft step refuses a claim head, so the claim commit is reverted first or the remedy would loop."""
    steps = (f"Return #{n} to draft (in cloud: MCP update_pull_request draft=true; on a computer: gh pr ready {n} --undo, route pr-draft-gh-cli-local; "
             f"route pr-draft-mcp-cloud), and after its draft run shows, run merge {n} --ready on the draft. On a stale page that first run pushes the rebuilt page and stays a draft. "
             f"After the draft run of the new head shows, run merge {n} --ready again (the ready checks and the ready mark; "
             f"in cloud that mark goes by REST, unmeasured, route pr-ready-gh-api-cloud; if it prints '#{n} stays a draft (', do what the reason after it says), "
             f"then run merge {n} --confirm to merge.")
    none = ' A base with merge.requiredChecks "none" heals a page on a head with no claim in --confirm itself: no draft step.'
    if not claim:
        return steps + none
    return (f"The head holds a Record-claim ({claim}) that this base claims nothing for. "
            f"Revert that claim commit on the branch, then run the records step: " + steps)

def base_merge_message(base, branch):
    """The message of a merge of origin/<base> into a lane branch: merge_base_in's merge and lane_lint's lint commit share it."""
    return f"Merge origin/{base} into {branch}"

def merge_base_in(wt, base, branch):
    """Merge origin/<base> into the head checked out in `wt`: a merge commit, parents the head then the tip, no fast-forward. -> its sha.
    Local only: nothing is pushed. The caller has read the merge as clean (holds_base), so a merge that fails here is a Stop, and the tree is left as it was."""
    c, out = _m.git(wt, *_m.identity(wt), "merge", "--no-ff", "-q", "-m", base_merge_message(base, branch), f"origin/{base}")
    if c:
        _, aborted = _m.git(wt, "merge", "--abort")
        raise _m.Stop(f"the merge of origin/{base} into {branch} failed, so nothing was pushed {_m.BASE_CITE}: {' '.join(out.split())[:200]}"
                   + (f" The abort said: {' '.join(aborted.split())[:200]}" if aborted.strip() else ""))
    return _m.git(wt, "rev-parse", "HEAD")[1]

def base_merge_commit(root, sha, base):
    """True when `sha` is a merge of the base into the branch, as merge_base_in makes it (the commit a heal pushes): two parents, the second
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
    """True when `base` is the default branch: a confirm heals a stale records page itself there, under any merge.requiredChecks (a list, "protection" or "none"), and the commits
    it pushes are this tool's own (proven_head). A quiet read of the config on origin; a config that cannot be read is False, so the relayed yes keeps the narrow form."""
    with _m.contextlib.redirect_stdout(_m.io.StringIO()):
        try:
            cfg = _m.load_config(root, base, path, " " + _m.RECORDS_CITE)
        except _m.Stop:
            return False
    return base == cfg["defaultBranch"]

def proven_head(root, live, base, merges=None, claims=False, until=None, generated=False):
    """The one reader of which head a PR's checks prove. Walk first parents down from `live` over this tool's own commits only, and return the commit under them, or
    `live` when none sits on top: a page-only commit (page_only, `proven`: a catalog or concept commit counts only when the generator proves it), and, where `merges()` is true, a merge of `base` that is git's clean merge of its parents
    (base_merge_commit). A heal pushes exactly those two: the base merged in, then the page rebuilt on it. `claims`: a Record-claim commit and its revert count too, for a relayed
    yes (relayed_head_holds), which binds to a head and needs no run; the checks of a claim commit are its own, so confirm leaves `claims` off. Any other commit ends the walk: a lane commit,
    an edited merge, a merge of a commit the base never got. `until`: stop at that sha (the relayed head). `generated`: a page commit of the records page alone is proved too (page_only `generated`),
    not carried by its shape; draft_step reads the draft run of the commit under the tool's own pages with it, since it hands that run to the commit above. `merges` is called at each merge commit, and
    the base is fetched at the first, once. Stacked clean merges of the base all carry, so a busy base never forces a second full run (decision merge-needs-current-base, rule d).
    A read that fails ends the walk at that commit, so the head counts as unproven, never as carried.
    Cost: one `git log` and one `page_only` read per commit walked. Each catalog or concept page commit adds one proof (page_is_generated), and a relayed-yes confirm makes that proof at least four times on the
    same top commit with no cache: the relayed-head check in `main`, `relayed_head_holds` in `confirm`, head_under_claims and this walk, and clean_merges_after adds one more. The total is unmeasured, and so is a proof's
    time (about 15 s and about 14 s are one write timing each of the catalog run and the concept run, the PC, Dec 3, 2026). Without `generated`, a records-only commit is carried by its shape, with no proof: the walk reads its subject and files, never the page's bytes. With it, the records page is proved too (page_only `generated`).
    The repair of a conflict on the records page (heal_page, ruling 22e) is three commits: the base's page, a clean merge of the base, the rebuilt page. A merge
    whose first parent P is a page-only commit, and whose first parent's parent and the base's commit conflict on the page alone, is that shape (repair_shape). It carries only
    when P's page is the base commit's page byte for byte, and the page-only commit just above the merge holds the generator's own page. When the shape does
    not hold, or a read of it could not run, the walk ends at the commit above the merge (the merge itself when it is the live head), so that commit's
    own checks are read and the head counts as unproven. Every other shape walks by the rules above."""
    base_read = []  # the one fetch of the base, made when a merge commit needs it

    def base_merge(sha):
        if not (base and merges and merges()):
            return False
        if not base_read:
            base_read.append(not _m.git(root, "fetch", "-q", "origin", f"+refs/heads/{base}:refs/remotes/origin/{base}")[0])
        if base_read[0] and base_merge_commit(root, sha, base):
            return True
        return False

    def repair_shape(parents, above):
        """-> True when the merge of `parents` is no repair's, or is a repair whose three commits are exactly the form; False when it is a repair of another form or a
        read could not run. `above` is the commit the walk came from, None at the live head."""
        first, second = parents
        try:
            page_parent = _m.page_only(root, first, strict=True)  # the shape only: the loop below reads `first` next with `proven`, so a catalog or concept commit under the merge is proved once, there. A failed read raises Stop: unknown, never "no page commit"
        except _m.Stop:
            return False
        if not page_parent:
            return True  # no page-only commit under the merge: a conflict between its parents would have failed base_merge_commit, so this is no repair
        try:
            state, _tree, files = _m.merge_tree(root, page_parent, second)
        except Exception:  # a merge-tree that cannot start or finish is a read that could not run, never a clean read
            return False
        if state == "clean":
            return True  # the page commit under the merge is a heal's own-tree page, with no conflict to repair
        if state != "conflict" or files != [_m.RECORDS_PAGE]:
            return False
        blobs = [_m.git(root, "rev-parse", f"{x}:{_m.RECORDS_PAGE}") for x in (first, second)]
        if any(c for c, _ in blobs) or blobs[0][1] != blobs[1][1]:
            return False  # the base's page must be taken byte for byte: a page with one more line is no repair
        if above is None or not _m.page_only(root, above):
            return False
        try:
            return _m.page_is_generated(root, above)  # the third commit holds the generator's own page: a hand edit under the subject is no carry
        except _m.Stop:
            return False
    sha, above = live, None
    while sha != until:
        c, row = _m.git(root, "log", "-1", "--format=%P%x09%s%x09%(trailers:key=Record-claim,valueonly,separator=%x2C)", sha)
        parents, subject, ids = (row.split("\t") + ["", ""])[:3]
        parents = parents.split()
        if c or not parents:
            return sha
        if (claims and (ids.strip() or subject.startswith('Revert "Claim record numbers"'))) or _m.page_only(root, sha, proven=True, generated=generated):
            pass
        elif len(parents) == 2 and base_merge(sha):
            if not repair_shape(parents, above):
                return above or sha
        else:
            return sha
        sha, above = parents[0], sha
    return sha

def relayed_head_holds(root, branch, relayed, live, base=None, heals=None):
    """True when the live head is the head a relayed yes named, or sits on it with only this tool's own commits between (proven_head, with claims): a Record-claim
    commit, its revert, a page-only commit, or, where `heals()` is true, a clean merge of `base`: the commits a heal pushes (heals_stale_page). Under any other setting a merge of the base moves the head. The walk follows
    first parents, so the base's own commits behind a merge are not read. The branch is fetched for the commits; the base only when a merge commit is met.
    A fetch or a log that fails, or a live head the fetch did not read, counts as a head that moved: the yes needs no more than a refusal."""
    if live == relayed:
        return True
    c, out = _m.git(root, "fetch", "-q", "origin", f"refs/heads/{branch}")
    if c or _m.git(root, "rev-parse", "FETCH_HEAD")[1].strip() != live:
        return False
    return proven_head(root, live, base, heals, claims=True, until=relayed) == relayed

def merged_page_stale(root, wt, base, base_ref):
    """True when the records page would be stale for the merge of the fresh base tip into the tree `wt`. A read that cannot run is False:
    the proof after the push reads again and refuses it, with the claim reverted."""
    c, out = _m.git(root, "fetch", "-q", "origin", f"+refs/heads/{base}:refs/remotes/origin/{base}")
    if c:
        return False
    try:
        return _m.records_proof(wt, base_ref) == "stale"
    except _m.Stop:
        return False

def take_base_page(wt, base_ref):
    """The first commit of a repair (heal_page, `page_conflict`): the head's tree with the records page set to the page of the tip of `base_ref`, byte for byte, as a
    page-only commit (PAGE_SUBJECT, so page_only reads it). The base's page is no generator output of the head's tree, so it has its own Verified line."""
    c, page = _m.sh(["git", "-C", wt, "show", f"{base_ref}:{_m.RECORDS_PAGE}"], raw=True)
    if c:
        raise _m.Stop(f"cannot read the records page of {base_ref}, so the conflict on it cannot be repaired and nothing was pushed {_m.RECORDS_CITE}")
    with open(_m.os.path.join(wt, *_m.RECORDS_PAGE.split("/")), "wb") as f:
        f.write(page)
    return _m.commit_claim(wt, None, _m.VERIFIED_BASE_PAGE.format(ref=base_ref))

def drop_pages(wt, base, branch, pages):
    """The repair of a conflict on pages the base keeps off main (off_main_pages): origin/<base> merged into the head, each conflicted page removed (`git rm`), one merge commit. -> its sha.
    The head's staged copy of a page (the generator's write) is discarded first. No page commit follows: the pages are not tracked after the merge. This merge is no clean merge of its
    parents, so proven_head never carries a run over it: the pushed head needs a run of its own. Local only; a merge that does not conflict on exactly `pages` aborts and nothing is pushed."""
    _m.git(wt, "reset", "-q", "--hard", "HEAD")
    _m.git(wt, *_m.identity(wt), "merge", "--no-ff", "--no-commit", "-q", f"origin/{base}")
    stuck = _m.conflicted(wt)
    c, out = (0, "") if stuck and set(stuck) <= set(pages) else (1, f"the merge conflicts in {', '.join(stuck) or 'no named path'}")
    if not c:
        c, out = _m.git(wt, "rm", "-q", "-f", "--", *stuck)
    if not c:
        c, out = _m.git(wt, *_m.identity(wt), "commit", "-q", "-m", base_merge_message(base, branch))
    if c:
        _m.git(wt, "merge", "--abort")
        raise _m.Stop(f"the merge of origin/{base} into {branch} could not drop {', '.join(pages)}, so nothing was pushed {_m.RECORDS_CITE}: {' '.join(out.split())[:200]}")
    return _m.git(wt, "rev-parse", "HEAD")[1]

REPAIR_UNCHANGED = ("the rebuilt records page changes nothing after the base's page is taken and the base is merged in, so the repair would leave two commits, "
                    "not the three that carry the proof. Nothing was pushed. Merge the base into the branch by hand and run again " + _m.RECORDS_CITE)

def heal_page(wt, base, branch, base_ref, rebuilt, stands, page_conflict=False, drop=()):
    """The commits that heal the records page of a ready PR, made in `wt` and pushed by the caller. A page stale on
    the head's own tree (`rebuilt`: rebuild_records changed it, and left it staged) is one page-only commit. Then, when the head lacks the base tip
    and the merge is clean (`stands`) and the merged page would still be stale, the base is merged in (a merge commit) and the page rebuilt on that
    tree, one more page-only commit. The merge is made only when the page needs it. -> True when it made a commit.
    `page_conflict` (ruling 22e, decision records-index-at-merge): the head conflicts with the base on the records page alone. The head's own-tree page commit is
    skipped, and the heal is exactly three commits, the only form proven_head carries a proof over: the base's page (take_base_page), a clean merge of the base,
    then the rebuilt page. A rebuild that changes nothing is a Stop (REPAIR_UNCHANGED): two commits would carry no proof, and nothing is pushed.
    `drop`: the pages the base keeps off main (off_main_pages) that the conflict names, so the base has no page to take: the repair is the one merge commit of drop_pages, with no page commit."""
    start = _m.git(wt, "rev-parse", "HEAD")[1]
    if page_conflict and drop:
        drop_pages(wt, base, branch, drop)
        return True
    if page_conflict:
        take_base_page(wt, base_ref)
        merge_base_in(wt, base, branch)
        if not _m.rebuild_records(wt):
            raise _m.Stop(REPAIR_UNCHANGED)
        _m.commit_claim(wt, None)
        return True
    if rebuilt:
        _m.commit_claim(wt, None)
    if stands and _m.records_proof(wt, base_ref) == "stale":
        merge_base_in(wt, base, branch)
        if _m.rebuild_records(wt):
            _m.commit_claim(wt, None)
    return _m.git(wt, "rev-parse", "HEAD")[1] != start

HEAL_BLOCKED = ("merge.requiredChecks is \"none\", so this tool reads no branch protection, and GitHub reads the pull request BLOCKED: the base's branch protection "
                "requires a check this head does not report. Name that check in merge.requiredChecks, or change the branch protection, and run again. " + _m.RECORDS_CITE)
HEAL_BLOCKED_LIST = ("the head's checks are green, and GitHub still reads the pull request BLOCKED: the base's rules require something else of this head (a review, or a check "
                     "outside merge.requiredChecks), which a heal commit would not meet either. Meet it, or change the branch protection, and run again. " + _m.RECORDS_CITE)

def wait_healed_head(host, n, sha, branch):
    """Wait, bounded, for GitHub to show the head `sha` this run pushed, so the merge call names a head GitHub holds. No check is waited on."""
    fresh = host.pr(n)
    if fresh["head"] != sha:
        fresh = _m.wait_pushed_head(host, n, fresh, host.now() + _m.PUSHED_HEAD_WAIT_MINUTES * 60, want=sha)
        if fresh is None:
            raise _m.Stop(f"{sha[:9]} is pushed to {branch}, but GitHub never showed it: after {_m.PUSHED_HEAD_WAIT_MINUTES} minutes the pull request still did not read it. "
                       f"The page commit stays on {branch}. Nothing was merged. Run again: it merges the pushed head {_m.RECORDS_CITE}")
